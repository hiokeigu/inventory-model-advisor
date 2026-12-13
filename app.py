from html import escape
from math import ceil
import hashlib
import importlib.util
from pathlib import Path
import streamlit as st
from comparison_table import render_comparison
from model_chart import render_model_chart
from plan_views import POISSON, SPEND, UNITS, render_plan_comparison, render_weekly_plan
from theme import css
from labels import model_name, objective_name

st.set_page_config(page_title='Inventory Model Advisor', page_icon='◌', layout='wide', initial_sidebar_state=380, menu_items={'Get Help':None,'Report a bug':None,'About':None})
st.markdown(css('''<style>
.stApp {color:$text;background:$bg}
[data-testid="stAppViewContainer"], [data-testid="stMain"], .stMain, [data-testid="stMainBlockContainer"] {background:transparent!important}
header[data-testid="stHeader"] {background:transparent!important}
[data-testid="stToolbarActions"], [data-testid="stMainMenu"], [data-testid="stAppDeployButton"], [data-testid="stDecoration"], #MainMenu, footer {display:none!important}
.stMain .block-container {max-width:1440px;padding-top:2.75rem;padding-bottom:2rem}
h1,h2,h3,h4 {font-weight:500!important;letter-spacing:-.03em}
h4 {font-size:1.05rem!important;padding:.2rem 0 0!important}

/* Green glass sidebar (team reference): the same clear green-tinted glass, here over a white page.
   Low-alpha green tint, thin green rim, faint top-left glow; active items are a slightly deeper green. */
section[data-testid="stSidebar"] {border:0!important;box-shadow:none!important;background:transparent!important}
section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {position:relative;isolation:isolate;margin:14px 0 14px 14px;height:calc(100vh - 28px);border-radius:20px;
  background:linear-gradient(170deg,rgba(98,140,100,.20) 0%,rgba(98,140,100,.12) 28%,rgba(98,140,100,.10) 100%)!important;
  -webkit-backdrop-filter:blur(24px) saturate(170%);backdrop-filter:blur(24px) saturate(170%);
  border:1px solid rgba(98,140,100,.34)!important;
  box-shadow:0 18px 44px -24px rgba(40,70,44,.35),inset 0 1px 0 rgba(255,255,255,.65)}
section[data-testid="stSidebar"] [data-testid="stSidebarContent"]::before {content:"";position:absolute;inset:0;border-radius:inherit;pointer-events:none;z-index:-1;
  background:radial-gradient(90% 24% at 0% 0%,rgba(98,140,100,.16),rgba(98,140,100,0) 70%),
             radial-gradient(60% 22% at 100% 62%,rgba(98,140,100,.07),rgba(98,140,100,0) 70%)}
[data-testid="stSidebarResizeHandle"] {opacity:0}
[data-testid="stSidebarHeader"] {justify-content:flex-start;padding:.85rem 1.15rem 0;height:3rem;min-height:0}
[data-testid="stSidebarHeader"] [data-testid="stLogoSpacer"] {display:none}
[data-testid="stSidebarCollapseButton"] {position:relative;z-index:2;display:block!important;visibility:visible!important;margin:0!important}
[data-testid="stSidebarCollapseButton"] button {width:34px;height:34px;border-radius:9px!important;background:rgba(98,140,100,.14)!important;
  border:1px solid rgba(98,140,100,.42)!important;color:#4f7a52!important}
[data-testid="stExpandSidebarButton"] {background:rgba(232,240,230,.9)!important;border:1px solid rgba(98,140,100,.42)!important;border-radius:10px!important;color:#4f7a52!important;
  -webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);box-shadow:0 6px 16px rgba(40,70,44,.14)}
[data-testid="stSidebarUserContent"] {padding:0 1.15rem 1.4rem}
.st-key-business_inputs [data-testid="stMarkdownContainer"]:has(h1) {pointer-events:none}
.st-key-business_inputs h1 {
  color:$text;font-size:1.36rem!important;font-weight:600!important;line-height:34px;
  margin:-3rem 0 0 3.4rem;padding:0;letter-spacing:-.035em;overflow-wrap:normal}
.st-key-business_inputs [data-testid="stVerticalBlock"] {gap:.45rem}
.st-key-business_inputs, .st-key-business_inputs p, .st-key-business_inputs label, .st-key-business_inputs h3,
.st-key-business_inputs [data-testid="stMarkdownContainer"] {color:$text!important}
.st-key-business_inputs h3 {font-size:1.08rem!important;padding:.1rem 0 .2rem!important;font-weight:600!important;letter-spacing:-.01em}
.st-key-business_inputs .unit-note {font-size:.8rem;color:$primary;line-height:1.3;margin-top:-.55rem}
.st-key-business_inputs [data-testid="stHorizontalBlock"]:has(.st-key-holding_unit_tabs) {margin-top:.55rem}
.st-key-business_inputs [data-testid="stHorizontalBlock"] {flex-wrap:nowrap;align-items:center}
.st-key-business_inputs [data-testid="stColumn"] {min-width:0!important}
.st-key-business_inputs [data-testid="stNumberInputContainer"] button {display:none}
.st-key-business_inputs .st-key-current_inventory [data-testid="stNumberInputContainer"] button {display:flex}
.st-key-business_inputs .st-key-budget_multiplier input {text-align:center;font-weight:600}
.st-key-business_inputs .st-key-apply_changes {margin-top:.6rem}
.st-key-business_inputs {gap:.95rem!important}
.st-key-business_inputs [data-testid="stSlider"] {margin:0 0 .35rem}
.st-key-business_inputs [data-testid="stSliderTickBar"] {opacity:1!important;pointer-events:none}
.st-key-business_inputs [data-testid="stSliderTickBar"] p {font-size:.7rem;color:$primary!important}
.st-key-business_inputs [data-testid="stSliderTickBar"]::before {
  content:"";position:absolute;inset:-3px 0 auto;height:4px;
  background:linear-gradient(to right,#91a58f 1px,transparent 1px) 0 0 / 10% 100%;border-right:1px solid #91a58f}
.st-key-business_inputs [data-testid="stSliderThumbValue"] {visibility:hidden}
.st-key-business_inputs [data-testid="stSlider"]:is(:active,:focus-within) [data-testid="stSliderThumbValue"] {
  visibility:visible;background:$card;padding:0 .35rem;border-radius:4px;box-shadow:0 1px 4px #293c3020}
.definition {font-size:.82rem;color:$muted;margin:-.6rem 0 .9rem .95rem}
.definition b {color:$text;font-weight:600}
.baseline-note {background:$highlight;border:1px solid rgba(98,140,100,.35);border-radius:10px;padding:.55rem .8rem;font-size:.86rem;color:$highlight_text;margin:.2rem 0 .4rem}
.plan-summary {border-left:3px solid $accent;padding:.1rem .9rem;margin-bottom:1rem;font-size:1.08rem;line-height:1.45;color:$text}
.plan-summary span {display:block;color:$primary;font-size:.86rem;margin-top:.2rem}
.st-key-business_objective [role="radiogroup"] {padding-top:.85rem;gap:.15rem;display:flex;flex-direction:column;align-items:stretch;width:100%}
.st-key-business_objective, .st-key-business_objective > div, .st-key-business_objective [role="radiogroup"] {width:100%!important;max-width:none!important}
.st-key-business_objective [role="radiogroup"] > div, .st-key-business_objective [role="radiogroup"] > div > label {width:100%!important;max-width:none!important}
.st-key-business_objective [role="radiogroup"] > div {padding:.4rem .6rem;border-radius:10px;margin:0;width:100%;box-sizing:border-box}
.st-key-business_objective [role="radiogroup"] > div:has(input:checked) {background:rgba(98,140,100,.22)}
.st-key-business_objective [role="radiogroup"] > div:hover {background:rgba(98,140,100,.12)}
.st-key-business_objective [role="radiogroup"] label > div:first-child {background:transparent!important;border:1.5px solid rgba(98,140,100,.55)!important;box-shadow:none!important}
.st-key-business_objective [role="radiogroup"] div:has(input:checked) label > div:first-child {border-color:$primary!important;background:radial-gradient(circle,$primary 0 3.5px,transparent 4px)!important}
.st-key-business_objective [role="radiogroup"] label > div:first-child > div {display:none}
.st-key-business_inputs [data-testid="stNumberInputContainer"] *, .st-key-lead_time_weekly * {background-color:transparent!important}
.st-key-business_inputs [data-testid="stNumberInputContainer"], .st-key-lead_time_weekly [data-baseweb="select"] {
  background:rgba(255,255,255,.72)!important;border:1px solid rgba(98,140,100,.26)!important;border-radius:11px!important;box-shadow:none}
.st-key-business_inputs [data-testid="stNumberInputContainer"] input, .st-key-business_inputs [data-baseweb="select"] div {color:$text!important}
.st-key-business_inputs button[aria-checked] {border-radius:9px!important;font-size:.72rem;padding:2px 9px!important;min-height:28px;white-space:nowrap;
  background:rgba(255,255,255,.45)!important;border:1px solid rgba(98,140,100,.24)!important}
.st-key-business_inputs button[aria-checked] p, .st-key-business_inputs button[aria-checked] [data-testid="stMarkdownContainer"] {color:$muted!important;font-size:.74rem}
.st-key-business_inputs button[aria-checked="true"] {background:rgba(98,140,100,.26)!important;border-color:rgba(98,140,100,.50)!important}
.st-key-business_inputs button[aria-checked="true"] p, .st-key-business_inputs button[aria-checked="true"] [data-testid="stMarkdownContainer"] {color:$text!important;font-weight:600}
.st-key-business_inputs .stButton button[kind="primary"] {background:rgba(98,140,100,.30)!important;border:1px solid rgba(98,140,100,.55)!important;border-radius:11px;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.5)}
.st-key-business_inputs .stButton button[kind="primary"]:hover {background:rgba(98,140,100,.42)!important}
.st-key-business_inputs .stButton button[kind="primary"] p {color:$text!important;font-weight:600}
@media (min-width:768px) and (max-height:890px) {
  .st-key-business_inputs {gap:.78rem!important}
  .st-key-business_inputs [data-testid="stNumberInputContainer"] {height:32px}
  .st-key-business_inputs [data-testid="stSlider"] [role="group"] > div {height:34px;padding-block:17px}
  .st-key-business_inputs [data-testid="stSliderTickBar"] {margin-top:-10px}
  .st-key-business_inputs [role="radiogroup"] > div {padding-block:.25rem}
}

.st-key-comparison h2 {font-size:clamp(1.5rem,2.2vw,2rem)!important;padding:.45rem 0 .6rem}
.st-key-comparison {gap:0!important}
.st-key-model_views [role="tablist"] {gap:1.25rem;justify-content:flex-end}
.st-key-model_views [role="tab"] {min-width:3.2rem}
.st-key-model_views [role="tab"][aria-selected="true"] p {font-weight:600;color:$primary}
/* Keep the cost and fill-rate rows aligned when the sidebar narrows the graph. */
.st-key-graph_area {overflow-x:auto}
.st-key-graph_area [data-testid="stHorizontalBlock"] {
  display:grid;grid-template-columns:minmax(430px,1.7fr) minmax(265px,1fr);min-width:730px}
.st-key-graph_area [data-testid="stColumn"] {width:100%!important;min-width:0!important}
.st-key-graph_area > [data-testid="stElementContainer"]:has([data-testid="stVegaLiteChart"]) {min-width:680px}
@media (min-width:350px) {
  .st-key-comparison h4 {position:absolute;top:.4rem;left:0;z-index:1;padding:0}
}
.plan-guide {display:flex;gap:.6rem .9rem;align-items:center;flex-wrap:wrap;line-height:1.4}
.plan-guide span {flex:1 1 15rem}
.plan-saved {background:$highlight;color:$highlight_text;border-radius:.5rem;padding:.45rem .8rem}
.st-key-save_plan_a button[kind="primary"] {background:$primary;border-color:$primary}
.st-key-links {border-top:1px solid $rule;padding-top:.45rem;margin-top:.75rem}
.st-key-links button p {font-size:.88rem;color:$primary;text-decoration:underline;text-underline-offset:3px}
.st-key-rec_card {background:$highlight;border:1px solid rgba(98,140,100,.35);border-radius:14px;padding:12px 14px 10px;min-height:118px;gap:.5rem!important}
.st-key-rec_card [data-testid="stMarkdownContainer"] {margin:0!important}
.rec-label {font-size:.78rem;color:#4f7a52}
.rec-name {font-family:Georgia,serif;font-size:1.3rem;line-height:1.2;color:$highlight_text;margin:.15rem 0}
.rec-note {font-size:.76rem;color:#4f7a52}
.st-key-rec_card [data-baseweb="select"] > div {background:rgba(255,255,255,.7)!important;border-color:rgba(98,140,100,.35)!important;min-height:34px}
[data-testid="stMetric"] {min-height:118px;background:rgba(255,255,255,.85);border:1px solid $border;border-radius:14px;padding:12px 14px 10px;box-shadow:0 1px 3px rgba(41,60,48,.05)}
[data-testid="stMetricLabel"] {font-size:.78rem;color:$muted}
[data-testid="stMetricLabel"] p {white-space:normal;line-height:1.25}
[data-testid="stMetricValue"] {font-family:Georgia,serif;font-size:clamp(1.35rem,2.1vw,2.2rem)}
[data-testid="stMetricDelta"] {font-size:.76rem}
@media (max-width:640px) {
  .st-key-rec_card, [data-testid="stMetric"] {min-height:0}
  .st-key-comparison h2 {line-height:1.2}
}
[data-testid="stExpander"] details {border-color:$rule}
</style>'''), unsafe_allow_html=True)

ENGINE_PATH=Path(__file__).with_name('engine.py')
ENGINE_REVISION=hashlib.sha256(ENGINE_PATH.read_bytes()).hexdigest()

@st.cache_resource
def load_backend(revision):
    # Load this source revision, rather than reusing an older imported engine.
    spec=importlib.util.spec_from_file_location('inventory_engine_'+revision,ENGINE_PATH)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def backend():
    return load_backend(ENGINE_REVISION)

@st.cache_data(show_spinner=False, max_entries=32)
def calculate(parameters, revision):
    carry,penalty,initial,lead,budget,holding_fixed,penalty_fixed,budget_fixed=parameters
    return load_backend(revision).evaluate(
        carry=carry,penalty=penalty,initial=initial,lead=lead,budget=budget,
        holding_per_unit_week=holding_fixed,penalty_per_unit=penalty_fixed,
        budget_per_week=budget_fixed,include_plans=True)

@st.cache_data(show_spinner=False)
def reference_spend(revision):
    """Average, lowest and highest weekly reference spend over the replay (the 1.0× budget)."""
    e = load_backend(revision)
    spends = []
    for t in e.sim_weeks[:-1]:  # no orders are placed in the final week
        known = e.wide.loc[e.wide.index < e.weeks[t]].notna().any().to_numpy()
        spends.append(float(e.RUN_RATE[t, known] @ e.COST[known]))
    return sum(spends) / len(spends), min(spends), max(spends)


# Stored option values stay unchanged; only the on-screen labels are shortened.
SHORT_LABELS={'% / Year':'% / yr','$/Unit/Week':'$ / wk','% of Gross Profit':'% gross profit',
              '$/Unit':'$ / unit','Multiplier':'× reference','$/Week':'$ / wk'}

def field(title, help_text, options, key, stacked=False):
    """Place the unit switch beside the name of the cost or budget, or under it when the labels are long."""
    if stacked:
        st.markdown(f'**{title}**', help=help_text)
        side = st
    else:
        heading, side = st.columns([1.25, 1], vertical_alignment='center')
        heading.markdown(f'**{title}**', help=help_text)
    return side.segmented_control(title+' units', options, default=options[0], width='stretch',
                                  selection_mode='single', required=True,
                                  format_func=SHORT_LABELS.get,
                                  label_visibility='collapsed', key=key)


def amount(label, key, default, step, target=st):
    if key not in st.session_state:
        st.session_state[key] = default
    return target.number_input(label, min_value=0., value=None, step=step, key=key,
                               label_visibility='collapsed', required=True, persist_state='page')


def budget_changed():
    st.session_state.budget_multiplier = st.session_state.budget_multiplier_slider


def budget_control():
    track, entry = st.columns([2.4, 1], vertical_alignment='center')
    label = 'Purchasing Budget (× Recent Weekly Cost)'
    number = amount(label, 'budget_multiplier', 1.25, .05, entry)
    # Retain an extended scale for the session if the user types above 2.5×.
    limit = max(st.session_state.get('budget_multiplier_scale', 2.5), ceil(number / 2.5) * 2.5)
    st.session_state.budget_multiplier_scale = limit
    if st.session_state.get('budget_multiplier_slider') != number:
        st.session_state.budget_multiplier_slider = number
    step = .05 if abs(number - round(number / .05) * .05) < 1e-8 else .01
    track.slider(label + ' slider', 0., limit, step=step, format='%.2f×',
                 label_visibility='collapsed', key='budget_multiplier_slider', on_change=budget_changed)
    return number


def order_summary(plans, week, model):
    orders = plans.loc[plans.Week.eq(week)]
    date = week.strftime('%b %d, %Y')
    if not orders.Order_Allowed.any():
        return f'For {date}, the simulation skips replenishment because delivery would fall after the final week.'
    units = orders[UNITS].sum()
    if round(units) == 0:
        return f'For {date}, the simulated {model} plan calls for no new orders.'
    spend = orders[SPEND].sum()
    budget = orders.Weekly_Purchasing_Budget.iloc[0]
    arrival = orders.Arrival_Week.iloc[0].strftime('%b %d')
    skus = int((orders[UNITS].round() > 0).sum())
    share = f' ({spend / budget:.1%} of the weekly budget)' if budget > 0 else ''
    return (f'Next step: order {units:,.0f} units across {skus} SKUs by {date} so they arrive on {arrival}, '
            f'spending ${spend:,.2f}{share}. Simulated {model} plan from the 2017 replay, not a live purchase order.')


def comparison_sentence(saved, current, week):
    a, b = [plan.loc[plan.Week.eq(week)] for plan in (saved, current)]
    units = round(b[UNITS].sum() - a[UNITS].sum())
    cost = round(b[SPEND].sum() - a[SPEND].sum(), 2)
    volume = (f'{abs(units):,.0f} {"more" if units > 0 else "fewer"} units' if units
              else 'the same number of units')
    spend = (f'${abs(cost):,.2f} {"more" if cost > 0 else "less"}' if cost
             else 'the same amount')
    return (f'In the Poisson simulation for {week:%b %d, %Y}, Plan B orders {volume} '
            f'and spends {spend} compared with Plan A.')


results_column=st.container()

with st.sidebar, st.container(key='business_inputs'):
    st.title('Inventory Model Advisor', anchor=False)
    st.markdown('### Business Objective')
    objective=st.radio('Business Objective',['Minimize Total Operating Cost','Maximize Fill Rate','Balanced (Pareto)'],format_func=objective_name,label_visibility='collapsed',key='business_objective')
    st.markdown('### Business Inputs')
    holding_mode=field('Holding Cost','What it costs to keep unsold stock: storage, insurance and money tied up. % / yr: annual share of each item’s purchase cost, charged weekly (÷ 52). $ / wk: one weekly charge per unit for all items.',
                       ['% / Year','$/Unit/Week'],'holding_unit_tabs')
    carry=.15
    holding_fixed=None
    if holding_mode=='% / Year':
        carry=amount('Holding Cost (% / Year)', 'holding_percent', 15., 1.)/100
    else:
        holding_fixed=amount('Holding Cost ($/Unit/Week)', 'holding_fixed', .10, .01)
    penalty_mode=field('Cost per Unfilled Unit','What you lose for each unit a customer wants but you can’t supply. % gross profit: share of that item’s estimated gross profit (assumed 33.18% margin) for each unfilled unit. $ / unit: one flat amount for each unfilled unit.',
                       ['% of Gross Profit','$/Unit'],'penalty_unit_tabs',stacked=True)
    penalty=.5
    penalty_fixed=None
    if penalty_mode=='% of Gross Profit':
        penalty=amount('Cost per Unfilled Unit (% of Gross Profit)', 'penalty_percent', 50., 10.)/100
    else:
        penalty_fixed=amount('Cost per Unfilled Unit ($/Unit)', 'penalty_fixed', 10., 1.)
    inventory_label, inventory_control = st.columns([1, 1], vertical_alignment='center')
    inventory_label.markdown('**Inventory**', help='Starting stock = historical average weekly demand × this multiplier. A DataCo demo assumption, not observed company stock.')
    inventory_label.markdown('<div class="unit-note">× avg demand</div>', unsafe_allow_html=True)
    initial=amount('Current Inventory (× Average Weekly Demand)', 'current_inventory', 1., .25, inventory_control)
    lead_label, lead_control = st.columns([1, 1], vertical_alignment='center')
    lead_label.markdown('**Lead Time**', help='Whole weeks between placing an order and receiving it. The simulation runs in weekly steps.')
    lead=lead_control.selectbox('Lead Time',[1,2,3],format_func=lambda value:f'{value} week'+('s' if value!=1 else ''),key='lead_time_weekly',label_visibility='collapsed')
    budget_mode=field('Weekly Budget','× reference: a multiple of the reference spend, which is what the previous four weeks’ average demand would cost to buy. It changes week by week. $ / wk: a fixed cap on weekly order spend.',
                      ['Multiplier','$/Week'],'budget_unit_tabs',stacked=True)
    budget=1.25
    budget_fixed=None
    if budget_mode=='Multiplier':
        budget=budget_control()
    else:
        budget_fixed=amount('Purchasing Budget ($/Week)', 'budget_fixed', 10000., 100.)
    ref_mean, ref_low, ref_high = reference_spend(ENGINE_REVISION)
    if budget_mode=='Multiplier':
        budget_note = (f'Reference ≈ ${ref_mean/1e3:,.1f}K/wk on average (${ref_low/1e3:,.0f}K–${ref_high/1e3:,.0f}K) · '
                       f'budget ≈ ${budget*ref_mean/1e3:,.1f}K/wk')
    else:
        budget_note = f'For scale: the reference spend averages ${ref_mean/1e3:,.1f}K/wk'
    st.markdown(f'<div class="unit-note">{escape(budget_note)}</div>', unsafe_allow_html=True)
    submitted=st.button('Apply Changes',type='primary',width='stretch',key='apply_changes')
    draft_parameters=(carry,penalty,initial,lead,budget,holding_fixed,penalty_fixed,budget_fixed)

with results_column:
    try:
        applied=st.session_state.get('applied_simulation',{})
        if (not applied or 'plans' not in applied or applied.get('revision')!=ENGINE_REVISION or
                (submitted and applied.get('parameters')!=draft_parameters)):
            with st.spinner('Simulating seven methods with weekly LP optimization…'):
                computed,plans=calculate(draft_parameters,ENGINE_REVISION)
            st.session_state.applied_simulation={'result':computed,'plans':plans,'parameters':draft_parameters,'revision':ENGINE_REVISION}
        applied=st.session_state.applied_simulation
        result=applied['result']
        engine=backend()
    except Exception as exc:
        st.error(f'Simulation unavailable: {exc}')
        st.info('No example results are substituted. See README for the required DataCo files and dependencies.')
        st.stop()

    if objective=='Balanced (Pareto)':
        candidates=result.loc[result.Pareto]
    elif objective=='Maximize Fill Rate':
        candidates=result.loc[result.Fill_Rate==result.Fill_Rate.max()]
    else:
        candidates=result.loc[result.Total_Simulated_Cost==result.Total_Simulated_Cost.min()]
    # Candidates follow the table's default order (operating cost ascending).
    candidates=candidates.sort_values('Total_Simulated_Cost',kind='stable')
    label='Recommended' if len(candidates)==1 else ('Best trade-off options' if objective=='Balanced (Pareto)' else 'Recommended · tie')

    def compact(value, signed=False):
        """$17.4K-style display; exact figures stay in tooltips, the chart, the table and CSVs."""
        size=abs(value)
        text=f'${size/1e6:.2f}M' if size>=1e6 else f'${size/1e3:.1f}K' if size>=1e3 else f'${size:,.0f}'
        return ('-' if value<0 else '+' if signed else '')+text

    summary = st.empty()
    st.markdown('<div class="definition"><b>Demand filled</b> (fill rate) = share of the units customers ordered that '
                'could be shipped from stock. Units that could not be shipped count as lost sales.</div>',
                unsafe_allow_html=True)
    # Header row: recommendation card plus three KPI cards.
    rec_col,a,b,c=st.columns([1.15,1,1,1],gap='small')
    with rec_col, st.container(key='rec_card'):
        if len(candidates)>1:
            note=f'{len(candidates)} best trade-off options' if objective=='Balanced (Pareto)' else f'Recommended · {len(candidates)} models tie exactly'
            st.markdown(f'<div class="rec-label">{note}</div>',unsafe_allow_html=True)
            chosen=st.selectbox('Inspect candidate metrics',candidates.Model.tolist(),format_func=model_name,label_visibility='collapsed')
            row=candidates.loc[candidates.Model==chosen].iloc[0]
        else:
            row=candidates.iloc[0]
            note='Lowest operating cost' if objective=='Minimize Total Operating Cost' else 'Most demand filled'
            st.markdown(f'<div class="rec-label">{label}</div><div class="rec-name">{escape(model_name(row.Model))}</div><div class="rec-note">{note}</div>',unsafe_allow_html=True)

    # KPI deltas use the four-week baseline from the same applied simulation.
    reference=result.set_index('Model').loc[engine.BASELINE]
    is_baseline=row.Model==engine.BASELINE
    def money_delta(value):
        return None if is_baseline else f'{compact(value, signed=True)} vs 4-wk avg'
    a.metric('Total Operating Cost',compact(row.Total_Simulated_Cost),
             money_delta(row.Total_Simulated_Cost-reference.Total_Simulated_Cost),delta_color='inverse',
             help=f'Exact: ${row.Total_Simulated_Cost:,.2f} (holding cost + cost of unfilled units over 26 weeks)')
    b.metric('Demand Filled',f'{row.Fill_Rate:.2%}',
             None if is_baseline else f'{100*(row.Fill_Rate-reference.Fill_Rate):+.2f} pp vs 4-wk avg',
             help=f'Exact: {row.Fill_Rate:.4%} of recorded demand filled')
    c.metric('Ending Inventory Value',compact(row.Final_Inventory_Value),
             money_delta(row.Final_Inventory_Value-reference.Final_Inventory_Value),delta_color='off',
             help=f'Exact: ${row.Final_Inventory_Value:,.2f} of stock left at purchase cost; reported separately from operating cost')
    if is_baseline:
        verdict = ('already the best choice for this cost profile' if len(candidates)==1
                   else 'one of the best trade-off options for this cost profile')
        st.markdown(f'<div class="baseline-note">The current simple method, the 4-week average, is {verdict}. '
                    'The cards compare every model against it, so there is no difference to show here.</div>',
                    unsafe_allow_html=True)

    with st.container(key='comparison'):
        st.header(objective_name(objective), anchor=False)
        st.markdown('#### Model comparison')
        graph, table_view = st.tabs(['Graph', 'Table'], key='model_views')
    with graph, st.container(key='graph_area'):
        render_model_chart(result, candidates.Model.tolist(), row.Model, objective, engine.BASELINE)
    with table_view:
        table=result[['Model','Total_Simulated_Cost','Fill_Rate','Final_Inventory_Value','Pareto']].rename(columns={'Total_Simulated_Cost':'Total Operating Cost','Fill_Rate':'Demand Filled','Final_Inventory_Value':'Ending Inventory Value','Pareto':'Best trade-off'})
        # Default order: recommended model(s) first, then operating cost ascending. Headers re-sort in the browser.
        table=(table.assign(_rank=~table.Model.isin(candidates.Model))
                    .sort_values(['_rank','Total Operating Cost'],kind='stable').drop(columns='_rank'))
        render_comparison(table.assign(Model=table.Model.map(model_name)), [model_name(m) for m in candidates.Model])
        st.download_button('Download comparison CSV',result.to_csv(index=False),'inventory_comparison.csv','text/csv',type='tertiary',icon=':material/download:')

    weekly, compare = st.tabs(['Replenishment plan', 'Compare plans A / B'], key='decision_views', on_change='rerun')
    with weekly:
        model_plans = applied['plans'].loc[applied['plans'].Model.eq(row.Model)]
        render_weekly_plan(model_plans, row.Model, applied['parameters'])
    with compare:
        render_plan_comparison(applied, draft_parameters)

    # Use the same applied rows and week as the visible plan, including after a lead-time change.
    if compare.open:
        poisson = applied['plans'].loc[applied['plans'].Model.eq(POISSON)]
        saved = st.session_state.get('plan_a')
        if saved and saved['parameters'] != applied['parameters']:
            sentence = comparison_sentence(saved['plans'], poisson, st.session_state.compare_week)
        else:
            sentence = order_summary(poisson, st.session_state.plan_week, POISSON)
    else:
        sentence = order_summary(model_plans, st.session_state.plan_week, model_name(row.Model))
    notice = '<span>Changes pending · Select Apply Changes to update the plan.</span>' if draft_parameters != applied['parameters'] else ''
    summary.markdown(f'<div class="plan-summary" role="status">{escape(sentence)}{notice}</div>',
                     unsafe_allow_html=True)

    @st.dialog('Methodology')
    def methodology():
        st.write('The simulation replays 26 weeks of DataCo orders from April 3 to September 25, 2017. '
                 'It compares six forecasting models with a four-week moving average.')
        st.write('Each week, a linear program chooses how much to order within the purchasing budget. '
                 'It uses each model’s past forecast errors to account for uncertainty and minimizes expected holding costs and the cost of unfilled units.')
        st.write('Demand filled is the share of recorded units supplied. A best trade-off option has no competitor that is both cheaper and fills more demand.')
        st.caption('Selected model windows in weeks · '+', '.join(f'{m} ({engine.selected[m][0]})' for m in engine.MODELS)+'.')
        st.caption('The app uses fixed forecasts. Model selection may overlap the evaluation period, so these results describe historical performance.')
        st.markdown('[Source Colab notebook](https://colab.research.google.com/drive/11l4MoVEO3ISTK1oTFFPnQTCF_EtvD9HN)')

    @st.dialog('Assumptions')
    def assumptions():
        st.markdown('**Demand**  \nRecorded orders stand in for demand. Missing records remain unknown. '
                    'For later delivery weeks, the simulation reuses the current forecast.')
        st.markdown('**Inventory**  \nStarting stock is estimated from historical orders. Unused stock carries over each week without automatic write-offs.')
        st.markdown('**Purchasing**  \nThe model makes decisions one week at a time and allows fractional units. '
                    'It skips orders that would arrive after the simulation ends.')
        st.markdown('**Operating cost**  \nThis includes holding costs and the cost of unfilled units. '
                    'Purchases use the weekly budget. Ending inventory is shown separately as an asset.')

    with st.container(key='links', horizontal=True, horizontal_alignment='center', gap='medium'):
        if st.button('Methodology', type='tertiary'):
            methodology()
        if st.button('Assumptions', type='tertiary'):
            assumptions()
