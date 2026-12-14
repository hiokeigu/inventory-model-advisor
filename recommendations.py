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
REQUEST_TIMEOUT = 8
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
    weekly = orders.loc[orders.Order_Allowed].groupby('Week')
    remaining = weekly.Weekly_Purchasing_Budget.first() - weekly[SPEND].sum()
    # Orders are whole units, so a capped week can leave less than one unit's price unspent.
    at_cap = remaining < weekly.Unit_Purchase_Cost.max() + .005
    return dict(inputs=settings(parameters),
                budget_usage=dict(order_weeks=len(remaining), at_cap=int(at_cap.sum())),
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
    return sha256(json.dumps(request_body(brief), sort_keys=True, allow_nan=False).encode()).hexdigest()


def decision_guidance(brief):
    """Give a conditional decision, with figures derived only from the replay."""
    comparing = brief['view'] == 'comparison'
    plans = brief['plans'] if comparing else {**brief['plans'], **brief['comparison_model']}
    (left, a), (right, b) = [(name, p['full_period']) for name, p in plans.items()]
    if not brief['same_cost_rates']:
        return 'Reprice both plans at the same rates before comparing operating costs. Compare service separately.'
    if brief['decision'] == 'Tie':
        return 'Use purchase spend and ending stock to break the tie if cash is limited.'
    cheap, costly = sorted([(left, a), (right, b)], key=lambda item: item[1]['operating_cost'])
    low, high = cheap[1], costly[1]
    if high['demand_filled_pct'] > low['demand_filled_pct'] and high['operating_cost'] > low['operating_cost']:
        if brief['objective'] == objective_name(SERVICE):
            return (f"Use {costly[0]} for maximum service. If {low['demand_filled_pct']:.3f}% is enough, "
                    f"{cheap[0]} costs less over the same period.")
        return (f"Use {cheap[0]} if {low['demand_filled_pct']:.3f}% demand filled meets your service target. "
                f"For a higher target, {costly[0]} reached {high['demand_filled_pct']:.3f}% at a higher cost.")
    winner = brief['decision'] if comparing else left
    other = right if winner == left else left
    preferred, alternative = plans[winner]['full_period'], plans[other]['full_period']
    if preferred['purchase_spend'] > alternative['purchase_spend']:
        return (f'Use {winner} if you can fund the additional orders. If cash is tight, '
                'compare the service loss with the cash released by a lower cap.')
    return (f'Use {winner} as the starting point. Check whether its cost and service still hold '
            'when the replenishment constraints change.')


def budget_evidence(brief):
    parts = []
    for name, plan in brief['plans'].items():
        usage = plan['budget_usage']
        parts.append(f"{name} used the full budget in {usage['at_cap']} of {usage['order_weeks']} ordering weeks.")
    return ' '.join(parts)


def trial_criterion(brief, code):
    """The test must stand on observed cash, cost and service, without invented thresholds."""
    service = brief['objective'] == objective_name(SERVICE)
    metrics = trial_plan(brief)['full_period']
    if code == 'middle_budget':
        test = 'Compare the midpoint with the previous B. Weigh the change in unfilled units against the cash required.'
    elif code == 'raise_budget':
        test = 'Check whether the drop in shortage penalties exceeds the added holding cost and the extra spending is affordable.'
    elif code == 'reduce_budget':
        test = 'Reject the cut if extra shortage penalties outweigh holding savings.'
    elif code == 'shorter_lead':
        test = 'Check whether earlier deliveries reduce unfilled units without building excess stock.'
    elif code == 'raise_stock':
        test = 'Check whether fewer early shortages justify carrying more starting stock.'
    elif code == 'longer_lead':
        test = 'Check the service loss if deliveries slip and the last order must move forward.'
    else:
        test = 'Check whether lower starting stock saves enough holding cost to offset extra shortages.'
    if service:
        return f"{test} Protect the current {metrics['demand_filled_pct']:.3f}% fill rate."
    if brief['objective'] == objective_name(COST):
        return f"{test} Aim to beat ${metrics['operating_cost']:,.2f} over the same 26 weeks while meeting your service target."
    return f"{test} Favor the trial if one metric improves without worsening the other."


def trial_plan(brief):
    return brief['plans']['Plan B'] if brief['view'] == 'comparison' else next(iter(brief['plans'].values()))


def local_notes(brief):
    """Always offer a runnable test, even if the provider fails or is unavailable."""
    plan = trial_plan(brief)
    usage = plan['budget_usage']
    constrained = usage['at_cap'] > usage['order_weeks'] / 2
    service = brief['objective'] == objective_name(SERVICE)
    short = plan['full_period']['unfilled_units'] > 0
    relax = short and (constrained or (service and usage['at_cap'] > 0))
    preferred = ['middle_budget']
    if relax:
        preferred += ['raise_budget', 'shorter_lead', 'raise_stock']
    elif service and short:
        preferred += ['shorter_lead', 'raise_stock']
    preferred += ['reduce_budget', 'reduce_stock', 'longer_lead']
    available = brief['scenarios']
    code = next((k for k in preferred if k in available), next(iter(available)))
    notes = dict(scenario_id=code, monitor=trial_criterion(brief, code))
    if brief['view'] == 'single':
        if constrained:
            risk = 'Frequent budget limits can leave too little cash to replenish fast sellers when several products need stock together.'
        elif short:
            risk = 'Check weeks with unfilled demand against the weekly cap before committing more cash. Extra budget only helps when the cap binds.'
        else:
            risk = 'Full service in the replay may depend on carrying surplus stock. Check ending inventory before committing cash.'
        notes['risk'] = risk
    else:
        for name, field in [('Plan A', 'plan_a'), ('Plan B', 'plan_b')]:
            p = brief['plans'][name]
            usage = p['budget_usage']
            notes[field] = ('Check whether the cash cap prevents timely replenishment when multiple items need stock.'
                            if usage['at_cap'] > usage['order_weeks'] / 2 else
                            'Check whether the inventory left at the end ties up cash needed for the next cycle.')
        if notes['plan_a'] == notes['plan_b']:
            notes['plan_b'] = 'Review the weeks with unfilled demand before adopting the changed inputs.'
    return notes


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


INSTRUCTIONS = """You advise a retail inventory manager. The app already displays its computed decision,
cost drivers and service difference. Treat them as fixed. Never rank, rename or select a winning plan.
Explain a concrete operational risk using the full replay. The only evidence is budget usage,
holding cost, shortage penalties, demand filled, purchase spend, and remaining inventory.
Ground each implication in an observed trade-off. Do not speculate about suppliers or external causes.
If the cap is rarely reached, explain why raising it may do little. If often reached, consider
whether the cash released is worth the unmet demand. Avoid symmetric boilerplate.
For minimum cost, explain when shortage penalties could outweigh holding savings. For service,
explain the cash or stock needed to protect fill. For trade-offs give a condition for each option.
Do not compare costs at different rates. Purchase spend draws on cash and ending stock is an asset.
Neither enters operating cost. Never promise savings or assume a service target.
Select one scenario_id from scenarios. Use middle_budget when available. In comparisons only B changes.
The app supplies the test criteria. Only explain why the selected test matters for this plan.
Use one short sentence per prose field. No numbers, currency, plan or model names, markup or generic advice.
Describe possibilities, not unobserved facts."""


def _fields(brief):
    return ['plan_a', 'plan_b'] if brief['view'] == 'comparison' else ['risk']


def request_body(brief):
    example = {'scenario_id': '<one supplied scenario key>'}
    if brief['view'] == 'single':
        example['risk'] = '<when the current choice could fail and why>'
    else:
        example.update(plan_a='<specific risk or condition for adopting A>',
                       plan_b='<different trade-off to consider before adopting B>')
    prompt = (INSTRUCTIONS + '\nReturn only JSON matching these keys. Replace all placeholders. '
              'Do not include a decision field.\n' + json.dumps(example))
    messages = [{'role': 'system', 'content': prompt},
                {'role': 'user', 'content': json.dumps(brief, allow_nan=False)}]
    return dict(model=MODEL, messages=messages, stream=False, max_tokens=384,
                thinking={'type': 'disabled'}, temperature=0.2,
                response_format={'type': 'json_object'})


def validate_notes(data, brief):
    fields = _fields(brief)
    if not isinstance(data, dict):
        raise AnalysisError('The response was not a structured brief.')
    # An unsolicited decision may never change the simulator's selection.
    if 'decision' in data:
        if data['decision'] != brief['decision']:
            raise AnalysisError('The response contradicted the simulation decision.')
        data = {k: v for k, v in data.items() if k != 'decision'}
    # Discard optional commentary. Only allowlisted fields can reach the UI.
    if not {'scenario_id', *fields}.issubset(data) or set(data) - {'scenario_id', *fields, 'monitor', 'trade_off'}:
        raise AnalysisError('The response had missing or unexpected fields.')
    code = data['scenario_id']
    if not isinstance(code, str) or code not in brief['scenarios']:
        raise AnalysisError('The proposed change is outside the available scenarios.')
    for field in fields:
        note = data[field]
        if (not isinstance(note, str) or not 10 <= len(note.strip()) <= 320
                or note.strip() == 'One specific sentence.'
                or re.search(r'[\d$%<>#*_\n]|https?://|\b(?:plan [ab]|winner|guarantee\w*|recommend\w*|'
                             r'choose|prefer\w*|suppliers?|vendors?|promotions?|seasonality)\b', note, re.I)):
            raise AnalysisError('The response failed the wording or numeric checks.')
    return {'scenario_id': code, 'monitor': trial_criterion(brief, code),
            **{field: data[field].strip() for field in fields}}


def generate(brief, key):
    """One bounded HTTPS call. Do not log the request, key or error body."""
    conn = HTTPSConnection('api.deepseek.com', timeout=REQUEST_TIMEOUT)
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
