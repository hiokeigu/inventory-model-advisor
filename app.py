from html import escape
import hashlib
import importlib.util
from pathlib import Path
import streamlit as st
from comparison_table import render_comparison
from model_chart import render_model_chart
from plan_views import render_plan_comparison, render_weekly_plan
from theme import css

st.set_page_config(page_title='Inventory Model Advisor', page_icon='◌', layout='wide', initial_sidebar_state=380, menu_items={'Get Help':None,'Report a bug':None,'About':None})
st.markdown(css('''<style>
.stApp {color:$text;background:$bg}
[data-testid="stAppViewContainer"], [data-testid="stMain"], .stMain, [data-testid="stMainBlockContainer"] {background:transparent!important}
header[data-testid="stHeader"] {background:transparent!important}
[data-testid="stToolbarActions"], [data-testid="stMainMenu"], [data-testid="stAppDeployButton"], [data-testid="stDecoration"], #MainMenu, footer {display:none!important}
.block-container {max-width:1440px;padding-top:1.6rem}
h1,h2,h3,h4 {font-weight:500!important;letter-spacing:-.03em}
h1 {font-family:Georgia,serif;font-size:2.6rem!important;padding-bottom:.4rem!important}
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
[data-testid="stSidebarHeader"] {padding:.85rem .9rem 0;height:3rem;min-height:0}
[data-testid="stSidebarCollapseButton"] {display:block!important;visibility:visible!important}
[data-testid="stSidebarCollapseButton"] button {width:34px;height:34px;border-radius:9px!important;background:rgba(98,140,100,.14)!important;
  border:1px solid rgba(98,140,100,.42)!important;color:#4f7a52!important}
[data-testid="stExpandSidebarButton"] {background:rgba(232,240,230,.9)!important;border:1px solid rgba(98,140,100,.42)!important;border-radius:10px!important;color:#4f7a52!important;
  -webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);box-shadow:0 6px 16px rgba(40,70,44,.14)}
[data-testid="stSidebarUserContent"] {padding:0 1.15rem 1.4rem}
.st-key-business_inputs [data-testid="stVerticalBlock"] {gap:.45rem}
.st-key-business_inputs, .st-key-business_inputs p, .st-key-business_inputs label, .st-key-business_inputs h3,
.st-key-business_inputs [data-testid="stMarkdownContainer"] {color:$text!important}
.st-key-business_inputs h3 {font-size:1.08rem!important;padding:.1rem 0 .2rem!important;font-weight:600!important;letter-spacing:-.01em}
.st-key-business_inputs .unit-note {color:$muted!important}
.st-key-business_inputs hr {margin:.35rem 0;border-color:rgba(98,140,100,.18)!important}
.st-key-business_objective [role="radiogroup"] {gap:.15rem;display:flex;flex-direction:column;align-items:stretch;width:100%}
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

.unit-note {font-weight:400;font-size:.82rem}
.eyebrow {font-size:.72rem;letter-spacing:.14em;color:$muted;text-transform:uppercase;margin:-.2rem 0 1.1rem}
.st-key-rec_card {background:$highlight;border:1px solid rgba(98,140,100,.35);border-radius:14px;padding:12px 14px 10px;min-height:118px;gap:.5rem!important}
.st-key-rec_card [data-testid="stMarkdownContainer"] {margin:0!important}
.rec-label {font-size:.78rem;color:#4f7a52}
.rec-name {font-family:Georgia,serif;font-size:1.3rem;line-height:1.2;color:$highlight_text;margin:.15rem 0}
.rec-note {font-size:.76rem;color:#4f7a52}
.st-key-rec_card [data-baseweb="select"] > div {background:rgba(255,255,255,.7)!important;border-color:rgba(98,140,100,.35)!important;min-height:34px}
[data-testid="stMetric"] {min-height:118px;background:rgba(255,255,255,.85);border:1px solid $border;border-radius:14px;padding:12px 14px 10px;box-shadow:0 1px 3px rgba(41,60,48,.05)}
[data-testid="stMetricLabel"] {font-size:.78rem;color:$muted}
[data-testid="stMetricValue"] {font-family:Georgia,serif;font-size:clamp(1.35rem,2.1vw,2.2rem)}
[data-testid="stMetricDelta"] {font-size:.76rem}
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

# Stored option values stay unchanged; only the on-screen labels are shortened.
SHORT_LABELS={'% / Year':'% / yr','$/Unit/Week':'$ / wk','% of Gross Profit':'% GP',
              '$/Unit':'$ / unit','Multiplier':'× ref','$/Week':'$ / wk'}

def field(title, help_text, options=None, key=None, note=None):
    """Header row: title with tooltip on the left; unit switch or unit note on the right."""
    heading, side = st.columns([1.25, 1], vertical_alignment='center')
    heading.markdown(f'**{title}**', help=help_text)
    if options:
        return side.segmented_control(title+' units', options, default=options[0],
                                      selection_mode='single', required=True,
                                      format_func=SHORT_LABELS.get,
                                      label_visibility='collapsed', key=key)
    if note:
        side.markdown(f'<div class="unit-note" style="text-align:right">{note}</div>', unsafe_allow_html=True)
    return None

st.title('Inventory Model Advisor')
results_column=st.container()

with st.sidebar, st.container(key='business_inputs'):
    st.markdown('### Business Objective')
    objective=st.radio('Business Objective',['Minimize Total Operating Cost','Maximize Fill Rate','Balanced (Pareto)'],label_visibility='collapsed',key='business_objective')
    st.markdown('### Business Inputs')
    holding_mode=field('Holding Cost','% / yr: annual share of each SKU’s estimated purchase cost, charged weekly (÷ 52). $ / wk: one weekly charge per unit for all SKUs.',
                       ['% / Year','$/Unit/Week'],'holding_unit_tabs')
    box=st
    carry=.15
    holding_fixed=None
    if holding_mode=='% / Year':
        carry=box.number_input('Holding Cost (% / Year)',min_value=0.,value=15.,step=1.,key='holding_percent',label_visibility='collapsed')/100
    else:
        holding_fixed=box.number_input('Holding Cost ($/Unit/Week)',min_value=0.,value=.10,step=.01,key='holding_fixed',label_visibility='collapsed')
    st.divider()
    penalty_mode=field('Stockout Penalty','% GP: share of each SKU’s estimated gross profit (assumed 33.18% margin) per unmet unit. $ / unit: one charge per unmet unit for all SKUs.',
                       ['% of Gross Profit','$/Unit'],'penalty_unit_tabs')
    box=st
    penalty=.5
    penalty_fixed=None
    if penalty_mode=='% of Gross Profit':
        penalty=box.number_input('Stockout Penalty (% of Gross Profit)',min_value=0.,value=50.,step=10.,key='penalty_percent',label_visibility='collapsed')/100
    else:
        penalty_fixed=box.number_input('Stockout Penalty ($/Unit)',min_value=0.,value=10.,step=1.,key='penalty_fixed',label_visibility='collapsed')
    st.divider()
    field('Inventory','Starting stock = historical average weekly demand × this multiplier. A DataCo demo assumption, not observed company stock.',
          note='× avg demand')
    initial=st.number_input('Current Inventory (× Average Weekly Demand)',min_value=0.,value=1.,step=.25,key='current_inventory',label_visibility='collapsed')
    st.divider()
    lead_label, lead_control = st.columns([1, 1], vertical_alignment='center')
    lead_label.markdown('**Lead Time**', help='Whole weeks between placing an order and receiving it. The simulation runs in weekly steps.')
    lead=lead_control.selectbox('Lead Time',[1,2,3],format_func=lambda value:f'{value} week'+('s' if value!=1 else ''),key='lead_time_weekly',label_visibility='collapsed')
    st.divider()
    budget_mode=field('Budget','× ref: multiple of the previous four weeks’ average demand, valued at purchase cost. $ / wk: a fixed cap on weekly order spend.',
                      ['Multiplier','$/Week'],'budget_unit_tabs')
    box=st
    budget=1.25
    budget_fixed=None
    if budget_mode=='Multiplier':
        budget=box.number_input('Purchasing Budget (× Recent Weekly Cost)',min_value=0.,value=1.25,step=.05,key='budget_multiplier',label_visibility='collapsed')
    else:
        budget_fixed=box.number_input('Purchasing Budget ($/Week)',min_value=0.,value=10000.,step=100.,key='budget_fixed',label_visibility='collapsed')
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
    label='Recommended' if len(candidates)==1 else ('Pareto candidates' if objective=='Balanced (Pareto)' else 'Recommended · tie')

    st.markdown('<div class="eyebrow">DataCo historical simulation · Apr 3 – Sep 25, 2017 · 26 weeks</div>',unsafe_allow_html=True)

    def compact(value, signed=False):
        """$17.4K-style display; exact figures stay in tooltips, the chart, the table and CSVs."""
        size=abs(value)
        text=f'${size/1e6:.2f}M' if size>=1e6 else f'${size/1e3:.1f}K' if size>=1e3 else f'${size:,.0f}'
        return ('-' if value<0 else '+' if signed else '')+text

    # Header row: recommendation card plus three KPI cards.
    rec_col,a,b,c=st.columns([1.15,1,1,1],gap='small')
    with rec_col, st.container(key='rec_card'):
        if len(candidates)>1:
            note=f'{len(candidates)} Pareto candidates' if objective=='Balanced (Pareto)' else f'Recommended · {len(candidates)} models tie exactly'
            st.markdown(f'<div class="rec-label">{note}</div>',unsafe_allow_html=True)
            chosen=st.selectbox('Inspect candidate metrics',candidates.Model.tolist(),label_visibility='collapsed')
            row=candidates.loc[candidates.Model==chosen].iloc[0]
        else:
            row=candidates.iloc[0]
            note='Lowest operating cost' if objective=='Minimize Total Operating Cost' else 'Highest fill rate'
            st.markdown(f'<div class="rec-label">{label}</div><div class="rec-name">{escape(row.Model)}</div><div class="rec-note">{note}</div>',unsafe_allow_html=True)

    # KPI deltas use the four-week baseline from the same applied simulation.
    reference=result.set_index('Model').loc[engine.BASELINE]
    is_baseline=row.Model==engine.BASELINE
    def money_delta(value):
        return None if is_baseline else f'{compact(value, signed=True)} vs 4-wk avg'
    a.metric('Total Operating Cost',compact(row.Total_Simulated_Cost),
             money_delta(row.Total_Simulated_Cost-reference.Total_Simulated_Cost),delta_color='inverse',
             help=f'Exact: ${row.Total_Simulated_Cost:,.2f} (holding cost + stockout penalty over 26 weeks)')
    b.metric('Fill Rate',f'{row.Fill_Rate:.2%}',
             None if is_baseline else f'{100*(row.Fill_Rate-reference.Fill_Rate):+.2f} pp vs 4-wk avg',
             help=f'Exact: {row.Fill_Rate:.4%} of recorded demand filled')
    c.metric('Ending Inventory Value',compact(row.Final_Inventory_Value),
             money_delta(row.Final_Inventory_Value-reference.Final_Inventory_Value),delta_color='off',
             help=f'Exact: ${row.Final_Inventory_Value:,.2f} of stock left at purchase cost; reported separately from operating cost')

    st.markdown('#### Model comparison')
    render_model_chart(result, candidates.Model.tolist(), row.Model, objective, engine.BASELINE)
    with st.expander('All models · table'):
        table=result[['Model','Total_Simulated_Cost','Fill_Rate','Final_Inventory_Value','Pareto']].rename(columns={'Total_Simulated_Cost':'Total Operating Cost','Fill_Rate':'Fill Rate','Final_Inventory_Value':'Ending Inventory Value','Pareto':'Pareto efficient'})
        # Default order: recommended model(s) first, then operating cost ascending. Headers re-sort in the browser.
        table=(table.assign(_rank=~table.Model.isin(candidates.Model))
                    .sort_values(['_rank','Total Operating Cost'],kind='stable').drop(columns='_rank'))
        render_comparison(table, candidates.Model.tolist())
        st.download_button('Download comparison CSV',result.to_csv(index=False),'inventory_comparison.csv','text/csv',type='tertiary',icon=':material/download:')

    weekly, compare = st.tabs(['Replenishment plan', 'Compare plans A / B'], key='decision_views')
    with weekly:
        model_plans = applied['plans'].loc[applied['plans'].Model.eq(row.Model)]
        render_weekly_plan(model_plans, row.Model, applied['parameters'])
    with compare:
        render_plan_comparison(applied)

    with st.expander('Methodology & assumptions'):
        st.table({
            'Area':['Forecasting models','Forecasting uncertainty','Optimization','Cost calculation','Inventory treatment','Lead time','Dataset'],
            'Summary':['Six trained models + four-week moving average baseline',
                       'Model-specific historical error buffers',
                       'Weekly budget-constrained linear programming',
                       'Holding cost + stockout penalty',
                       'Carried forward; no automatic write-off',
                       'Current forecast approximates future demand',
                       'DataCo historical orders · 26-week simulation']
        })
        st.caption('Selected model windows: '+', '.join(f'{m} ({engine.selected[m][0]})' for m in engine.MODELS)+'.')
        st.caption('Recorded orders proxy demand; forecasts are fixed and never retrained in the app. Purchase spend limits orders and is not added to operating cost; ending inventory is reported separately as an asset. '
                   'Order quantities are continuous and the optimizer is myopic; orders arriving after the horizon are suppressed. Lead time carries the current forecast forward rather than fitting multi-step forecasts. '
                   'Missing demand records remain unknown. Model-window selection may overlap evaluation weeks, so results are retrospective.')
        st.markdown('[Source Colab notebook](https://colab.research.google.com/drive/11l4MoVEO3ISTK1oTFFPnQTCF_EtvD9HN)')
