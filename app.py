from html import escape
import hashlib
import importlib.util
from pathlib import Path
import streamlit as st
from comparison_table import render_comparison
from model_chart import render_model_chart
from plan_views import render_plan_comparison, render_weekly_plan
from theme import css

st.set_page_config(page_title='Inventory Model Advisor', page_icon='◌', layout='wide', menu_items={'Get Help':None,'Report a bug':None,'About':None})
st.markdown(css('''<style>
.stApp {color:$text;background:
  radial-gradient(340px 300px at 150px 330px, rgba(110,150,100,.30), transparent 70%),
  radial-gradient(320px 300px at 260px 760px, rgba(160,196,150,.32), transparent 70%),
  radial-gradient(260px 220px at 420px 180px, rgba(226,214,180,.35), transparent 70%),
  $bg fixed}
[data-testid="stAppViewContainer"], [data-testid="stMain"], .stMain, [data-testid="stMainBlockContainer"] {background:transparent!important}
header[data-testid="stHeader"], [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], #MainMenu, footer {display:none!important}
.block-container {max-width:1440px;padding-top:1.2rem}
h1,h2,h3,h4 {font-weight:500!important;letter-spacing:-.03em}
h1 {font-family:Georgia,serif;font-size:2.6rem!important;padding-bottom:.4rem!important}
h4 {font-size:1.05rem!important;padding:.2rem 0 0!important}
.st-key-business_inputs {background:linear-gradient(155deg,rgba(255,255,255,.72),rgba(255,255,255,.38));
  -webkit-backdrop-filter:blur(22px) saturate(170%);backdrop-filter:blur(22px) saturate(170%);
  border:1px solid rgba(255,255,255,.85);border-radius:20px;padding:20px 20px 22px;
  box-shadow:0 10px 36px rgba(41,60,48,.10),0 1px 2px rgba(41,60,48,.06),inset 0 1px 0 rgba(255,255,255,.95),inset 0 -1px 0 rgba(98,123,90,.08)}
.st-key-business_inputs [data-baseweb="input"], .st-key-business_inputs [data-baseweb="select"] > div,
.st-key-business_inputs [data-testid="stSegmentedControl"] button:not([kind$$="Active"]) {background:rgba(255,255,255,.62)!important;border-color:rgba(41,60,48,.10)!important}
.st-key-business_inputs [data-baseweb="input"] > div, .st-key-business_inputs [data-baseweb="input"] input, .st-key-business_inputs [data-testid="stNumberInputStepDown"], .st-key-business_inputs [data-testid="stNumberInputStepUp"] {background:transparent!important}
.st-key-business_inputs hr {border-color:rgba(41,60,48,.08)}
.st-key-business_inputs [data-testid="stVerticalBlock"] {gap:.45rem}
.st-key-business_inputs h3 {font-size:1.15rem!important;padding:.1rem 0 .2rem!important}
.st-key-business_inputs hr {margin:.35rem 0;}
.st-key-business_inputs [data-testid="stSegmentedControl"] button {border-radius:16px;font-size:.72rem;padding:2px 7px;min-height:28px;white-space:nowrap}
.st-key-business_inputs [data-testid="stNumberInput"] input {border-radius:20px}
.unit-note {font-weight:400;color:$muted;font-size:.82rem}
.eyebrow {font-size:.72rem;letter-spacing:.14em;color:$muted;text-transform:uppercase;margin-bottom:.15rem}
.recommendation {font-size:1.55rem;line-height:1.3;color:$text;font-family:Georgia,serif}
.recommendation.multiple {font-size:1.2rem}
.recommendation span {font-family:inherit;font-size:.95rem;color:$muted;letter-spacing:.02em;margin-right:.5rem;font-family:system-ui,sans-serif}
[data-testid="stMetric"] {background:$card;border:1px solid $border;border-radius:14px;padding:14px 14px 10px;box-shadow:0 1px 3px rgba(41,60,48,.05)}
[data-testid="stMetricLabel"] {font-size:.78rem;color:$muted}
[data-testid="stMetricValue"] {font-family:Georgia,serif;font-size:clamp(1.35rem,2.1vw,2.2rem)}
[data-testid="stMetricDelta"] {font-size:.76rem}
.stButton button[kind="primary"] {background:$primary;color:white;border:0;border-radius:10px}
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
SHORT_LABELS={'% / Year':'% / yr','$/Unit/Week':'$/unit/wk','% of Gross Profit':'% profit',
              '$/Unit':'$/unit','Multiplier':'× ref','$/Week':'$/wk'}

def field(title, help_text, note=None):
    st.markdown(f'**{title}**' + (f' <span class="unit-note">{note}</span>' if note else ''), help=help_text, unsafe_allow_html=True)

def unit_row(title, options, key):
    """Value box on the left, unit switch on the right. Stored option values are unchanged."""
    value, switch = st.columns([0.95, 1.15], vertical_alignment='center')
    mode = switch.segmented_control(title+' units', options, default=options[0],
                                    selection_mode='single', required=True,
                                    format_func=SHORT_LABELS.get,
                                    label_visibility='collapsed', key=key)
    return mode, value

st.title('Inventory Model Advisor')
inputs_column,results_column=st.columns([3,7.4],gap='large')

with inputs_column, st.container(key='business_inputs'):
    st.markdown('### Business Objective')
    objective=st.radio('Business Objective',['Minimize Total Operating Cost','Maximize Fill Rate','Balanced (Pareto)'],label_visibility='collapsed',key='business_objective')
    st.markdown('### Business Inputs')
    field('Holding Cost','% mode: annual share of each SKU’s estimated purchase cost, charged weekly (÷ 52). $ mode: one weekly charge per unit for all SKUs.')
    holding_mode,box=unit_row('Holding Cost',['% / Year','$/Unit/Week'],'holding_unit_tabs')
    carry=.15
    holding_fixed=None
    if holding_mode=='% / Year':
        carry=box.number_input('Holding Cost (% / Year)',min_value=0.,value=15.,step=1.,key='holding_percent',label_visibility='collapsed')/100
    else:
        holding_fixed=box.number_input('Holding Cost ($/Unit/Week)',min_value=0.,value=.10,step=.01,key='holding_fixed',label_visibility='collapsed')
    st.divider()
    field('Stockout Penalty','% mode: share of each SKU’s estimated gross profit (assumed 33.18% margin) per unmet unit. $ mode: one charge per unmet unit for all SKUs.')
    penalty_mode,box=unit_row('Stockout Penalty',['% of Gross Profit','$/Unit'],'penalty_unit_tabs')
    penalty=.5
    penalty_fixed=None
    if penalty_mode=='% of Gross Profit':
        penalty=box.number_input('Stockout Penalty (% of Gross Profit)',min_value=0.,value=50.,step=10.,key='penalty_percent',label_visibility='collapsed')/100
    else:
        penalty_fixed=box.number_input('Stockout Penalty ($/Unit)',min_value=0.,value=10.,step=1.,key='penalty_fixed',label_visibility='collapsed')
    st.divider()
    field('Current Inventory','Starting stock = historical average weekly demand × this multiplier. A DataCo demo assumption, not observed company stock.',
          note='× avg weekly demand')
    initial=st.number_input('Current Inventory (× Average Weekly Demand)',min_value=0.,value=1.,step=.25,key='current_inventory',label_visibility='collapsed')
    st.divider()
    lead_label, lead_control = st.columns([1, 1.25], vertical_alignment='center')
    lead_label.markdown('**Lead Time**', help='Whole weeks between placing an order and receiving it. The simulation runs in weekly steps.')
    lead=lead_control.selectbox('Lead Time',[1,2,3],format_func=lambda value:f'{value} week'+('s' if value!=1 else ''),key='lead_time_weekly',label_visibility='collapsed')
    st.divider()
    field('Purchasing Budget','× mode: multiple of the previous four weeks’ average demand, valued at purchase cost. $ mode: a fixed cap on weekly order spend.')
    budget_mode,box=unit_row('Purchasing Budget',['Multiplier','$/Week'],'budget_unit_tabs')
    budget=1.25
    budget_fixed=None
    if budget_mode=='Multiplier':
        budget=box.number_input('Purchasing Budget (× Recent Weekly Cost)',min_value=0.,value=1.25,step=.05,key='budget_multiplier',label_visibility='collapsed')
    else:
        budget_fixed=box.number_input('Purchasing Budget ($/Week)',min_value=0.,value=10000.,step=100.,key='budget_fixed',label_visibility='collapsed')
    submitted=st.button('Apply Changes',type='primary',width='stretch')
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
    names=' · '.join(escape(x) for x in candidates.Model)
    if len(candidates)>1:
        line, picker = st.columns([2.6, 1], vertical_alignment='center')
        line.markdown(f'<div class="recommendation multiple"><span>{label}</span>{names}</div>',unsafe_allow_html=True)
        chosen=picker.selectbox('Inspect candidate metrics',candidates.Model.tolist(),label_visibility='collapsed')
        row=candidates.loc[candidates.Model==chosen].iloc[0]
    else:
        st.markdown(f'<div class="recommendation"><span>{label}</span>{names}</div>',unsafe_allow_html=True)
        row=candidates.iloc[0]

    # KPI deltas use the four-week baseline from the same applied simulation.
    reference=result.set_index('Model').loc[engine.BASELINE]
    is_baseline=row.Model==engine.BASELINE
    def money_delta(value):
        return None if is_baseline else f'{"-" if value<0 else "+"}${abs(value):,.2f} vs 4-wk avg'
    a,b,c=st.columns(3)
    a.metric('Estimated Total Operating Cost',f'${row.Total_Simulated_Cost:,.2f}',
             money_delta(row.Total_Simulated_Cost-reference.Total_Simulated_Cost),delta_color='inverse')
    b.metric('Fill Rate',f'{row.Fill_Rate:.2%}',
             None if is_baseline else f'{100*(row.Fill_Rate-reference.Fill_Rate):+.2f} pp vs 4-wk avg')
    c.metric('Ending Inventory Value',f'${row.Final_Inventory_Value:,.2f}',
             money_delta(row.Final_Inventory_Value-reference.Final_Inventory_Value),delta_color='off')

    st.markdown('#### Model comparison')
    render_model_chart(result, candidates.Model.tolist(), row.Model)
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
