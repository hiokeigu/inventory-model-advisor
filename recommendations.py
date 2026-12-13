"""Decision rules and optional, on-demand explanations of aggregate simulation results."""
from hashlib import sha256
from http.client import HTTPSConnection, HTTPException
import json
import re
from time import monotonic
from threading import Lock
from collections import deque

from scenarios import options
from labels import model_name, objective_name
from plan_views import POISSON, SPEND, UNITS, settings

MODEL = 'deepseek-v4-pro'
EFFORT = 'high'
COST = 'Minimize Total Operating Cost'
SERVICE = 'Maximize Fill Rate'
BALANCED = 'Balanced (Pareto)'


def weekly_reference(engine, week):
    """Use exactly the engine's lagged quantities, eligible products and purchase costs."""
    t = engine.weeks.get_loc(week)
    eligible = engine.wide.loc[engine.wide.index < week].notna().any().to_numpy()
    return float(engine.RUN_RATE[t, eligible] @ engine.COST[eligible])


def _metrics(row):
    return dict(operating_cost=round(float(row.Total_Simulated_Cost), 2),
                holding_cost=round(float(row.Holding_Cost), 2),
                unfilled_unit_cost=round(float(row.Lost_Sales_Penalty), 2),
                demand_filled_pct=round(float(row.Fill_Rate) * 100, 4),
                unfilled_units=round(float(row.Unmet_Demand_Units), 2),
                ending_stock_value=round(float(row.Final_Inventory_Value), 2))


def _plan(row, orders, parameters, week):
    selected = orders.loc[orders.Week.eq(week)]
    return dict(inputs=settings(parameters),
                full_period=dict(**_metrics(row), purchase_spend=round(float(orders[SPEND].sum()), 2)),
                selected_week=dict(order_allowed=bool(selected.Order_Allowed.any()),
                                   budget=round(float(selected.Weekly_Purchasing_Budget.iloc[0]), 2),
                                   purchase_spend=round(float(selected[SPEND].sum()), 2),
                                   order_units=round(float(selected[UNITS].sum()), 2)))


def compare_decision(objective, a, b, same_rates):
    """Apply the objective to the full replay. Neither the selected week nor the LLM votes."""
    if not same_rates and objective != SERVICE:
        return 'Align cost assumptions'
    # Treat differences under display precision as ties.
    cost = round(float(b.Total_Simulated_Cost - a.Total_Simulated_Cost), 2)
    fill = round(float(b.Fill_Rate - a.Fill_Rate) * 100, 3)
    if objective == COST:
        advantage = cost
    elif objective == SERVICE:
        advantage = -fill
    elif objective == BALANCED:
        if (cost > 0 and fill > 0) or (cost < 0 and fill < 0):
            return 'Trade-off'
        advantage = cost or -fill
    else:
        raise ValueError('Unknown business objective')
    return 'Plan A' if advantage > 0 else 'Plan B' if advantage < 0 else 'Tie'


def difference(value, money=False):
    if money:
        return f'${abs(value):,.2f} {"lower" if value < 0 else "higher"}' if value else 'unchanged'
    return f'{abs(value):.3f} percentage points {"lower" if value < 0 else "higher"}' if value else 'unchanged'


def trial_outcome(objective, cost, fill):
    """Interpret displayed deltas against the original objective, including ties."""
    if objective == COST:
        if not cost:
            return 'Both options tie on cost.'
        return 'The scenario cuts cost.' if cost < 0 else 'The previous settings cost less.'
    if objective == SERVICE:
        if not fill:
            return 'Both options fill the same share of demand.'
        return 'The scenario fills more demand.' if fill > 0 else 'The previous settings fill more demand.'
    if objective != BALANCED:
        raise ValueError('Unknown business objective')
    if not (cost or fill):
        return 'Both options tie on cost and service.'
    if cost * fill > 0:
        return 'Higher service comes at a higher cost.'
    return ('The scenario improves the cost–service balance.' if cost < 0 or fill > 0
            else 'The previous settings offer a better cost–service balance.')


def _impact(a, b, subject, reference, objective, same_rates=True):
    """Use unrounded simulation aggregates for all differences, then format once."""
    dc = round(float(b.Total_Simulated_Cost - a.Total_Simulated_Cost), 2)
    df = round(float(b.Fill_Rate - a.Fill_Rate) * 100, 3)
    du = round(float(b.Unmet_Demand_Units - a.Unmet_Demand_Units), 2)
    units = f' ({abs(du):,.2f} {"fewer" if du < 0 else "more"} units unfilled)' if du else ''
    service = f'Demand filled is {difference(df)}{units}.'
    if not same_rates:
        return (f'{subject} and {reference} use different cost rates. Reprice both before ranking costs. '
                f'For {subject} versus {reference}, demand filled is {difference(df)}{units}.')
    base = float(a.Total_Simulated_Cost)
    pct = f' ({abs(dc)/base:.1%})' if base > 0 and dc and abs(dc)/base >= .0005 else ''
    cost = f'Operating cost is {difference(dc, True)}{pct}.'
    holding = round(float(b.Holding_Cost - a.Holding_Cost), 2)
    unmet = round(float(b.Lost_Sales_Penalty - a.Lost_Sales_Penalty), 2)
    if holding * unmet < 0:
        (first, x), (second, y) = sorted([('holding cost', holding), ('unfilled-unit cost', unmet)],
                                         key=lambda item: -abs(item[1]))
        drivers = (f'A ${abs(x):,.2f} {"drop" if x < 0 else "rise"} in {first} '
                   f'{"outweighs" if dc else "offsets"} a ${abs(y):,.2f} {"drop" if y < 0 else "rise"} in {second}.')
    else:
        drivers = f'Holding cost is {difference(holding, True)} and unfilled-unit cost is {difference(unmet, True)}.'
    lines = [service, cost, drivers] if objective == SERVICE else [cost, drivers, service]
    return f'{subject} vs {reference} over 26 weeks. ' + ' '.join(lines)


def _tests(parameters, other=None):
    return {code: change.description for code, change in options(parameters, other).items()}


def single_brief(applied, row, orders, week, objective, baseline, candidates):
    results = applied['result']
    other = results.loc[results.Model.ne(row.Model)]
    # When the baseline is selected, show the cheapest alternative for a useful comparison.
    peer = (other.loc[other.Model.eq(baseline)].iloc[0] if row.Model != baseline else
            other.sort_values('Total_Simulated_Cost', kind='stable').iloc[0])
    name = model_name(row.Model)
    if objective == BALANCED and len(candidates) > 1:
        # Compare with a different efficient option when the baseline is dominated.
        efficient = other.loc[other.Model.isin(candidates)]
        peer = efficient.sort_values('Total_Simulated_Cost', kind='stable').iloc[0]
    peer_orders = applied['plans'].loc[applied['plans'].Model.eq(peer.Model)]
    if len(candidates) > 1:
        verdict = 'Trade-off' if objective == BALANCED else 'Tie'
        title = f'{name} is one of {len(candidates)} tied options'
        if objective == BALANCED:
            if row.Total_Simulated_Cost == peer.Total_Simulated_Cost and row.Fill_Rate == peer.Fill_Rate:
                title = f'{name} and {model_name(peer.Model)} tie on cost and service'
                verdict = 'Tie'
            else:
                cheaper, better = sorted([row, peer], key=lambda r: r.Total_Simulated_Cost)
                title = f'{model_name(cheaper.Model)} for lower cost or {model_name(better.Model)} for higher service'
    else:
        verdict = 'Selected model'
        title = {COST: f'{name} has the lowest simulated operating cost',
                 SERVICE: f'{name} fills the most demand',
                 BALANCED: f'{name} offers the best cost and service combination'}[objective]
    return dict(view='single', week=str(week.date()), objective=objective_name(objective),
                decision=verdict, title=title, same_cost_rates=True,
                evidence=_impact(peer, row, name, model_name(peer.Model), objective),
                scenarios=_tests(applied['parameters']),
                plans={name: _plan(row, orders, applied['parameters'], week)},
                comparison_model={model_name(peer.Model): _plan(peer, peer_orders, applied['parameters'], week)},
                candidates=[model_name(m) for m in candidates])


def comparison_brief(applied, saved, week, objective):
    a = saved['metrics']
    b = applied['result'].set_index('Model').loc[POISSON]
    orders = applied['plans'].loc[applied['plans'].Model.eq(POISSON)]
    def rates(p):
        return p[0], p[1], p[5], p[6]
    same = rates(saved['parameters']) == rates(applied['parameters'])
    verdict = compare_decision(objective, a, b, same)
    reason = {COST: 'has the lowest operating cost', SERVICE: 'fills more demand',
              BALANCED: 'offers a better balance of cost and service'}[objective]
    title = {'Tie': 'Both plans tie on the selected objective',
             'Align cost assumptions': 'Use the same cost rates before choosing a plan'}.get(
                 verdict, f'{verdict} {reason}')
    if verdict == 'Trade-off':
        title = ('Plan A for lower cost or Plan B for higher service' if a.Total_Simulated_Cost < b.Total_Simulated_Cost
                 else 'Plan B for lower cost or Plan A for higher service')
    return dict(view='comparison', week=str(week.date()), objective=objective_name(objective),
                model=POISSON, decision=verdict, title=title, same_cost_rates=same,
                evidence=_impact(a, b, 'Plan B', 'Plan A', objective, same),
                scenarios=_tests(applied['parameters'], saved['parameters']),
                plans={'Plan A': _plan(a, saved['plans'], saved['parameters'], week),
                       'Plan B': _plan(b, orders, applied['parameters'], week)})


def fingerprint(brief):
    return sha256(json.dumps([MODEL, EFFORT, INSTRUCTIONS, brief], sort_keys=True, allow_nan=False).encode()).hexdigest()


class AnalysisError(Exception):
    """Only safe, predefined messages may be shown to the user."""


class RequestLimit:
    """A process-wide burst and hourly limit, including failed requests."""
    def __init__(self):
        self.times = deque()
        self.lock = Lock()

    def reserve(self):
        with self.lock:
            now = monotonic()
            while self.times and self.times[0] <= now - 3600:
                self.times.popleft()
            if len(self.times) >= 60 or (len(self.times) >= 6 and self.times[-6] > now - 60):
                raise AnalysisError('The shared analysis limit has been reached. Try again later.')
            self.times.append(now)


INSTRUCTIONS = """Write an executive decision brief for a retail manager reviewing a historical simulation.
The app displays the decision, objective, exact evidence and suggested input change. Echo decision exactly.
Use the supplied evidence and do not repeat numbers, names, rankings or headings in the prose.
Operating cost equals holding cost plus unfilled-unit cost over the full period. These are the only
two costs that can offset each other. Purchase spend draws on a weekly cash budget. Ending inventory
is an asset valued at purchase cost. Never net either against operating cost or claim realized savings.
Use the full period to assess policy. The selected week is context only. If rates differ, avoid
cost rankings across plans. Never assume a service target, available funds or a causal explanation.
For cost priority, explain which cost component matters and the service risk. For demand filled,
explain the cost or inventory commitment of higher service. For balanced trade-offs, say when each
alternative makes sense. Respect ties. Keep each sentence under twenty words, in plain English.
For a single model write risk, a concrete condition under which the choice might fail.
For a comparison write plan_a and plan_b, a distinct managerial implication for each.
Select exactly one scenario_id from scenarios. Use middle_budget when offered to test a compromise.
In comparisons the change applies only to B. In monitor, state what to check in this test and why.
Do not restate the parameter change or promise a result. Do not direct live purchases.
Use no digits, currency signs, markdown or plan labels in prose. Omit filler and avoid generic advice."""


def _fields(brief):
    return ['plan_a', 'plan_b', 'monitor'] if brief['view'] == 'comparison' else ['risk', 'monitor']


def request_body(brief):
    example = {'decision': brief['decision'], 'scenario_id': 'one of the supplied scenario keys'}
    example.update({field: 'One specific sentence.' for field in _fields(brief)})
    prompt = (INSTRUCTIONS + '\nReturn only a JSON object with exactly these keys. '
              'Replace all placeholders and keep the decision.\n' + json.dumps(example))
    messages = [{'role': 'system', 'content': prompt},
                {'role': 'user', 'content': json.dumps(brief, allow_nan=False)}]
    # Allow room for thinking while keeping the visible notes short.
    return dict(model=MODEL, messages=messages, stream=False, max_tokens=6144,
                thinking={'type': 'enabled'}, reasoning_effort=EFFORT,
                response_format={'type': 'json_object'})


def validate_notes(data, brief):
    fields = _fields(brief)
    if (not isinstance(data, dict) or set(data) != {'decision', 'scenario_id', *fields}
            or data['decision'] != brief['decision']):
        raise AnalysisError('The response did not match the simulation decision.')
    code = data['scenario_id']
    if not isinstance(code, str) or code not in brief['scenarios']:
        raise AnalysisError('The proposed change is outside the available scenarios.')
    for field in fields:
        note = data[field]
        if (not isinstance(note, str) or not 10 <= len(note.strip()) <= 320
                or note.strip() == 'One specific sentence.'
                or re.search(r'[\d$%<>#*_\n]|https?://|\b(?:plan [ab]|winner|guarantee\w*|recommend\w*|choose|prefer\w*)\b', note, re.I)):
            raise AnalysisError('The response failed the wording or numeric checks.')
    return {'scenario_id': code, **{field: data[field].strip() for field in fields}}


def generate(brief, key):
    """One bounded HTTPS call. Do not log the request, key or error body."""
    conn = HTTPSConnection('api.deepseek.com', timeout=90)
    try:
        conn.request('POST', '/chat/completions', json.dumps(request_body(brief)).encode(),
                     {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
        response = conn.getresponse()
        if response.status in (401, 403, 404):
            raise AnalysisError('Check your DeepSeek API key and access to DeepSeek V4 Pro.')
        if response.status == 402:
            raise AnalysisError('The DeepSeek API account has insufficient balance.')
        if response.status == 429:
            raise AnalysisError('The API rate or usage limit has been reached.')
        if response.status != 200:
            raise AnalysisError('The analysis service could not complete the request.')
        result = json.loads(response.read(1000000))
        choices = result.get('choices')
        if not isinstance(choices, list) or len(choices) != 1:
            raise AnalysisError('DeepSeek did not return a single answer.')
        reason = choices[0].get('finish_reason')
        if reason == 'length':
            raise AnalysisError('DeepSeek reached the token limit before finishing.')
        if reason == 'content_filter':
            raise AnalysisError('DeepSeek filtered the response.')
        if reason != 'stop':
            raise AnalysisError('The analysis was incomplete.')
        # Parse only the final answer. Never display or store reasoning_content.
        content = choices[0]['message'].get('content')
        if not isinstance(content, str) or not content.strip():
            raise AnalysisError('No usable analysis was returned.')
        return validate_notes(json.loads(content), brief)
    except TimeoutError:
        raise AnalysisError('The DeepSeek request timed out.') from None
    except (HTTPException, OSError, ValueError, KeyError, TypeError, AttributeError):
        raise AnalysisError('The analysis service was unavailable or returned an invalid response.') from None
    finally:
        conn.close()
