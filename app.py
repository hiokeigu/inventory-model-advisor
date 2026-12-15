from html import escape
from math import ceil
import hashlib
import importlib.util
import os
from pathlib import Path
import streamlit as st
import recommendations as advice
import scenarios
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
.budget-context {font-size:.82rem;line-height:1.5;color:$highlight_text;background:rgba(255,255,255,.45);border:1px solid rgba(82,107,80,.18);border-radius:10px;padding:.5rem .7rem;margin:.15rem 0 .8rem}
.budget-context .budget-avg {display:block;margin-top:.35rem;padding-top:.35rem;border-top:1px solid rgba(82,107,80,.15);font-size:.74rem;color:$primary;opacity:.85}
.st-key-business_inputs .st-key-penalty_unit_tabs {margin-top:-.45rem}
.budget-context div {display:flex;justify-content:space-between;gap:.5rem;flex-wrap:wrap}
.budget-context strong {font-variant-numeric:tabular-nums}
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
.definition {font-size:.82rem;color:$muted;margin:0 0 .9rem}
.definition b {color:$text;font-weight:600}
.baseline-note {background:$highlight;border:1px solid rgba(98,140,100,.35);border-radius:10px;padding:.55rem .8rem;font-size:.86rem;color:$highlight_text;margin:.2rem 0 .4rem}
.detail-table {width:100%;border-collapse:separate;border-spacing:0;border:1px solid rgba(41,60,48,.1);border-radius:.6rem;font-size:.9rem;margin:.3rem 0 .8rem}
.detail-table th, .detail-table td {padding:.45rem .75rem;border-bottom:1px solid rgba(41,60,48,.08);text-align:left;font-weight:400}
.detail-table tr:last-child th, .detail-table tr:last-child td {border-bottom:none}
.detail-table thead th {color:$muted}
.detail-table tbody th {color:$muted;width:55%}
.detail-table td {color:$text;border-left:1px solid rgba(41,60,48,.08)}
.detail-table tr.key-row th, .detail-table tr.key-row td {background:#eef3ea;color:$highlight_text;font-weight:600}
.zero-note {font-size:.85rem;color:$muted;margin:-.4rem 0 .8rem}
.detail-table .tip {position:relative;display:inline-flex;align-items:center;justify-content:center;width:1.05rem;height:1.05rem;margin-left:.4rem;border:1px solid rgba(82,107,80,.5);border-radius:50%;font-size:.7rem;color:$primary;cursor:help;vertical-align:.1em}
.detail-table .tip:hover::after, .detail-table .tip:focus::after {content:attr(data-tip);position:absolute;left:1.4rem;top:50%;transform:translateY(-50%);z-index:20;width:20rem;padding:.55rem .7rem;border-radius:.5rem;background:#293c30;color:#fff;font-size:.8rem;line-height:1.4;white-space:normal;box-shadow:0 6px 18px rgba(0,0,0,.18)}
.app-name {font-size:.95rem;font-weight:600;color:$primary;letter-spacing:.01em;margin:0 0 -.35rem}
.plan-summary {margin:.2rem 0 1rem;color:$text}
.plan-summary .act-main {font-family:Georgia,serif;font-weight:700;font-size:clamp(1.5rem,2.3vw,1.9rem);line-height:1.25;color:$highlight_text}
.plan-summary .act-tag {margin-right:.35rem}
.plan-summary .act-sub {font-size:.98rem;line-height:1.5;color:$text;margin-top:.35rem}
.plan-summary .act-text {font-size:1.05rem;line-height:1.45}
.plan-summary .pending {display:block;color:$primary;font-size:.86rem;font-weight:600;margin-top:.35rem}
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
  .st-key-business_inputs {gap:.58rem!important}
  .st-key-business_inputs .st-key-apply_changes {margin-top:.15rem}
  .budget-context {line-height:1.45}
  .st-key-business_inputs [data-testid="stNumberInputContainer"] {height:32px}
  .st-key-business_inputs [data-testid="stSlider"] [role="group"] > div {height:34px;padding-block:17px}
  .st-key-business_inputs [data-testid="stSliderTickBar"] {margin-top:-10px}
  .st-key-business_inputs [role="radiogroup"] > div {padding-block:.25rem}
}

.st-key-comparison h2 {font-size:clamp(1.5rem,2.2vw,2rem)!important;padding:0 0 .6rem}
.sec-head {display:flex;align-items:baseline;gap:.6rem;margin:1.4rem 0 .6rem}
.sec-head.sec-two {margin-top:2.4rem}
.sec-num {font-family:Georgia,serif;font-size:1.3rem;line-height:1;color:#a9bda1}
.sec-title {font-size:1.3rem;font-weight:600;color:$highlight_text;letter-spacing:-.01em}
.st-key-business_objective [role="radiogroup"] {display:inline-flex!important;flex-direction:row!important;gap:2px!important;background:#fff;border:1px solid rgba(82,107,80,.18);border-radius:10px;padding:3px;width:auto!important}
.st-key-business_objective [role="radiogroup"] > div {margin:0!important;padding:.28rem .85rem;border-radius:8px;cursor:pointer}
.st-key-business_objective [role="radiogroup"] > div[data-selected="true"] {background:#dfe9d9}
.st-key-comparison [role="tablist"]::after {display:none}
.st-key-business_objective [role="radiogroup"] > div:not([data-selected="true"]):hover {background:#f3f7f1}
.st-key-business_objective [data-testid="stRadioOption"] > div > div:first-child {display:none!important}
.st-key-business_objective [data-testid="stRadioOption"] {padding:0!important;margin:0!important}
@media (min-width:900px) {
  .st-key-comparison {position:relative}
  .st-key-comparison > .st-key-business_objective {position:absolute;top:-.15rem;left:0;z-index:2;width:auto!important}
}
.st-key-business_objective [role="radiogroup"] p {font-size:.88rem;color:$highlight_text}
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
.price-example {background:$panel;border-left:3px solid $accent;padding:.7rem 1rem;margin-bottom:.9rem;
  border-radius:0 8px 8px 0;line-height:1.6;color:$highlight_text;font-variant-numeric:tabular-nums}
.st-key-recommendation {margin-top:.7rem;padding:1rem 1.15rem;background:$panel;
  border-left:3px solid $accent;border-radius:0 10px 10px 0;gap:.55rem!important}
.advice-title {font-size:1.2rem;font-weight:600;letter-spacing:-.02em;line-height:1.4}
.st-key-recommendation button[kind="primary"] {background:$primary;border-color:$primary}
.st-key-recommendation button[kind="primary"]:hover {background:$highlight_text}
.st-key-recommendation button[kind="primary"]:disabled {background:$highlight;border-color:$border;opacity:1}
.st-key-recommendation button[kind="primary"]:disabled p {color:$highlight_text}
.advice-scope {font-size:.9rem;color:$primary;line-height:1.45}
.advice-body {line-height:1.5;max-width:none;overflow-wrap:anywhere;padding:.55rem 0 .95rem}
.rec-row {display:grid;grid-template-columns:12rem 1fr;gap:1rem;padding:.75rem 0;border-top:1px solid $rule}
.rec-label {font-size:.8rem;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:$primary;padding-top:.15rem}
.rec-label small {display:block;font-weight:400;letter-spacing:0;text-transform:none;color:$muted;font-size:.75rem}
.rec-text {font-size:1.02rem}
.rec-text b.good {color:#3c6e3c} .rec-text b.bad {color:#8a5a2b}
.rec-status {font-size:.85rem;color:#b3261e;margin-top:.15rem}
.rec-test {font-size:1.12rem;font-weight:700}
.rec-crit {font-size:.92rem;color:$muted;margin-top:.1rem}
@media (max-width: 640px) {.rec-row {grid-template-columns:1fr;gap:.2rem}}
.brief-label {font-size:.92rem;font-weight:600;color:$primary;margin:.8rem 0 .15rem}
.brief-verdict {font-size:clamp(1.4rem,2vw,1.7rem);font-weight:700;line-height:1.3;font-family:Georgia,serif;color:$highlight_text;margin:.35rem 0 .7rem}
.trial-sentence {font-size:1.18rem;font-weight:600;line-height:1.45;color:$highlight_text;margin:.35rem 0 .2rem}
.trial-scroll {overflow-x:auto;margin:.65rem 0}
.trial-scroll table {width:100%;font-variant-numeric:tabular-nums;font-size:.9rem}
.trial-scroll :is(td,th) {text-align:right;border:0!important;border-bottom:1px solid $border!important;white-space:nowrap;padding:.45rem .65rem!important}
.trial-scroll :is(td,th):first-child {text-align:left}
.trial-scroll th {color:$primary}
.trial-scroll tr:nth-child(-n+2) td {background:$card;font-weight:600}
.trial-scroll tr:nth-child(3) td:first-child,.trial-scroll tr:nth-child(4) td:first-child {padding-left:1.4rem!important}
.trial-change {font-size:.9rem;color:$primary;margin:.25rem 0 .6rem}
@media (max-width:640px) {
  .st-key-trial_result .advice-title {padding-left:2.4rem}
  .st-key-trial_result {scroll-margin-top:3rem}
  .trial-scroll table, .trial-scroll tbody {display:block}
  .trial-scroll thead {position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
  .trial-scroll tr {display:grid;grid-template-columns:repeat(3,minmax(0,1fr))}
  .trial-scroll tr td:first-child {grid-column:1/-1;border:0!important;font-weight:600}
  .trial-scroll tr td {padding:.4rem .15rem!important;font-size:clamp(.7rem,3.25vw,.88rem);white-space:normal;overflow-wrap:anywhere}
  .trial-scroll tr td[data-label]::before {content:attr(data-label);display:block;font-size:.72rem;color:$primary;font-weight:400}
}
.st-key-trial_result {border-top:2px solid $accent;padding:.8rem 0;gap:.5rem!important}
.st-key-trial_result button:focus-visible,.st-key-recommendation button:focus-visible {outline:2px solid $primary;outline-offset:3px}
.advice-body p {margin:.25rem 0 .5rem}
.advice-body strong {color:$highlight_text;margin-right:.4rem}
.advice-assets {font-size:.88rem;color:$primary;margin-top:.45rem}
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
    spends = [advice.weekly_reference(e, e.weeks[t]) for t in e.sim_weeks[:-1]]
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


@st.cache_resource
def analysis_limit():
    return advice.RequestLimit()


@st.cache_data(ttl=3600, max_entries=128, show_spinner=False)
def cached_analysis(identity, _brief, _key):
    """Only identical aggregate requests reuse a validated result. Never cache credentials."""
    analysis_limit().reserve()
    return advice.generate(_brief, _key)


def api_key():
    key = os.getenv('DEEPSEEK_API_KEY')
    if not key:
        try:
            key = st.secrets.get('advisor', {}).get('DEEPSEEK_API_KEY') or st.secrets.get('DEEPSEEK_API_KEY')
        except (st.errors.StreamlitSecretNotFoundError, ValueError, AttributeError):
            return ''
    return key.strip() if isinstance(key, str) else ''


def run_trial(change, model, view):
    """Compute first. A failed solver run must leave both input and applied state intact."""
    current = st.session_state.applied_simulation
    try:
        params = change.apply(current['parameters'])
        with st.spinner('Replaying 26 weeks with the suggested input…'):
            result, plans = calculate(params, ENGINE_REVISION)
    except Exception:
        st.error('The scenario could not be simulated. Your inputs and saved plan are unchanged.')
        return
    trial = dict(before=current, model=model, change=change, view=view,
                 objective=st.session_state.get('business_objective','Minimize Total Operating Cost'))
    after = dict(result=result, plans=plans, parameters=params, revision=ENGINE_REVISION)
    st.session_state.scenario_update = (after, change, trial)
    st.rerun()


def render_trial(trial, applied, pending):
    change = trial['change']
    rows = scenarios.trial_rows(trial['before'], applied, trial['model'])
    original = 'Previous B' if trial['view'] == 'comparison' else 'Original'
    with st.container(key='trial_result'):
        st.markdown(f'<div class="advice-title" role="heading" aria-level="3">Scenario results</div>'
                    f'<div class="trial-change">{escape(change.description)} · {escape(model_name(trial["model"]))} · 26 weeks</div>',
                    unsafe_allow_html=True)
        cost_diff, fill_diff = round(float(rows[0][-1]), 2), round(float(rows[1][-1]), 3)
        # State both changes plainly with their size; a tiny change should read as tiny.
        cost_text = (f"{'reduces' if cost_diff < 0 else 'increases'} operating cost by ${abs(cost_diff):,.2f}"
                     if cost_diff else 'leaves operating cost unchanged')
        fill_text = (f"{'reduces' if fill_diff < 0 else 'increases'} demand filled by {abs(fill_diff):.3f} percentage points"
                     if fill_diff else 'leaves demand filled unchanged')
        st.markdown(f'<div class="trial-sentence">This scenario {cost_text} and {fill_text}, '
                    f'compared with the previous settings.</div>', unsafe_allow_html=True)
        table = (f'<div class="trial-scroll"><table aria-label="Scenario results over 26 weeks"><thead><tr>'
                 f'<th>Measure</th><th>{original}</th><th>Scenario</th><th>Change</th></tr></thead><tbody>')
        for label, before, after, diff in rows:
            rate = label == 'Demand filled'
            def fmt(value):
                return f'{value:.3f}%' if rate else f'${value:,.2f}'
            delta = round(float(diff), 3 if rate else 2)
            sign = '+' if delta > 0 else '−' if delta < 0 else ''
            amount = f'{abs(delta):.3f} pp' if rate else fmt(abs(delta))
            table += (f'<tr><td>{label}</td><td data-label="{original}">{fmt(before)}</td>'
                      f'<td data-label="Scenario">{fmt(after)}</td><td data-label="Change">{sign}{amount}</td></tr>')
        st.markdown(table + '</tbody></table></div>', unsafe_allow_html=True)
        st.caption('Operating cost combines holding and unfilled-unit costs. Purchase spend uses cash. Ending stock is an asset.')
        if change.index == 3:
            st.caption('A different lead time also changes the last week when orders can arrive within the simulation.')
        with st.container(horizontal=True):
            if st.button('Restore previous inputs', key='restore_trial', disabled=pending):
                st.session_state.scenario_update = (trial['before'], change, None)
                st.rerun()
            if st.button('Keep scenario', key='keep_trial', disabled=pending):
                del st.session_state['trial']
                st.rerun()
        if pending:
            st.caption('Revert your edits to restore the previous inputs, or apply them to end this comparison.')


def rec_row(label, content, source=''):
    note = f'<small>{escape(source)}</small>' if source else ''
    return f'<div class="rec-row"><div class="rec-label">{label}{note}</div><div class="rec-text">{content}</div></div>'


def signed_money(value):
    value = round(value, 2)
    sign = '+' if value > 0 else '−' if value < 0 else ''
    return f'{sign}${abs(value):,.0f}'


def why_line(brief):
    """Cost drivers and budget use, all from the replay."""
    plans = brief['plans']
    if brief['view'] == 'comparison':
        a, b = plans['Plan A'], plans['Plan B']
        usage = ' · '.join(f"{n} used the full budget in <b>{p['budget_usage']['at_cap']} of {p['budget_usage']['order_weeks']}</b> weeks"
                           for n, p in plans.items())
        if not brief['same_cost_rates']:
            return f'Plan A and Plan B use different cost rates, so their costs are not comparable. {usage}'
        ref, cur, lead = a['full_period'], b['full_period'], 'Plan B compared with Plan A'
    else:
        (name, plan), = plans.items()
        (peer, other), = brief['comparison_model'].items()
        ref, cur, lead = other['full_period'], plan['full_period'], f'Compared with {escape(peer)}'
        u = plan['budget_usage']
        usage = f"{escape(name)} used the full budget in <b>{u['at_cap']} of {u['order_weeks']}</b> weeks"
    def item(label, key):
        d = cur[key] - ref[key]
        tone = 'good' if d < 0 else 'bad' if d > 0 else ''
        return f'{label} <b class="{tone}">{signed_money(d) if round(d, 2) else "unchanged"}</b>'
    return f"{lead}: {item('Holding cost', 'holding_cost')} · {item('Lost-sale penalty', 'unfilled_unit_cost')} · {usage}"


def render_analysis(brief, pending, model):
    """Only the visible, applied plan can initiate an API request."""
    identity = advice.fingerprint(brief)
    cache = st.session_state.setdefault('analysis_cache', {})
    notes = cache.get(identity)
    comparing = brief['view'] == 'comparison'
    scope = 'Poisson · Plan A vs Plan B' if brief['view'] == 'comparison' else next(iter(brief['plans']))
    with st.container(key='recommendation'):
        with st.container(horizontal=True, vertical_alignment='center', horizontal_alignment='distribute'):
            st.markdown('<div class="advice-title" role="heading" aria-level="3">AI Recommendation</div>'
                        f'<div class="advice-scope">{escape(scope)} · {escape(brief["objective"])}</div>',
                        width='content', unsafe_allow_html=True)
            pressed = st.button('Generate Analysis' if notes is None else 'Analysis ready',
                                type='primary', key='analyze_' + identity, disabled=pending or notes is not None,
                                help='DeepSeek V4 Pro receives the applied settings and aggregate results. No product or customer records.')
        if pending:
            st.caption('Apply your input changes before generating an analysis.')
            return
        failed_id, error = st.session_state.get('analysis_error', (None, ''))
        if not pressed and notes is None and failed_id != identity:
            st.caption('Get a decision brief and a scenario to test.')
            return
        body = f'<div class="brief-verdict">{escape(brief["title"])}</div>' + rec_row('Key cost drivers', why_line(brief))
        panel = st.empty()
        if pressed and notes is None:
            # First paint is local. It stays useful even on a slow network.
            panel.markdown(f'<div class="advice-body">{body}</div>', unsafe_allow_html=True)
            key = api_key()
            if not key:
                error = 'AI is off. Set DEEPSEEK_API_KEY in Streamlit Secrets to enable it.'
            else:
                try:
                    with st.spinner('Reviewing risks and the next test…'):
                        notes = cached_analysis(identity, brief, key)
                except advice.AnalysisError as exc:
                    error = str(exc)
            if notes:
                if len(cache) >= 24:
                    cache.pop(next(iter(cache)))
                cache[identity] = notes
                st.session_state.pop('analysis_error', None)
                st.rerun()
            st.session_state.analysis_error = (identity, error)

        ai_ready = notes is not None
        if not ai_ready:
            notes = advice.local_notes(brief)
            reason = (error or '').strip()
            body = (f'<div class="rec-status">AI not available. {escape(reason)} '
                    'Showing rule-based guidance from the simulation. Select Generate Analysis to retry.</div>' + body)
        source = 'AI · DeepSeek' if ai_ready else 'Rule-based'
        if comparing:
            risk = ''.join(f'<p><strong>{label}</strong>{escape(notes[k])}</p>'
                           for k, label in [('plan_a', 'Plan A'), ('plan_b', 'Plan B')])
        else:
            risk = escape(notes['risk'])
        body += rec_row('Potential risk', risk, source)
        prior_a = st.session_state.plan_a['parameters'] if comparing else None
        choices = scenarios.options(st.session_state.applied_simulation['parameters'], prior_a)
        change = choices[notes['scenario_id']]
        target = 'Plan B · ' if comparing else ''
        body += rec_row('Suggested scenario', f'<div class="rec-test">{target}{escape(change.description)}</div>'
                                    f'<div class="rec-crit">{escape(notes["monitor"])}</div>')
        panel.markdown(f'<div class="advice-body">{body}</div>', unsafe_allow_html=True)
        if 'trial' not in st.session_state:
            if st.button('Try Suggested Scenario', key='try_' + identity, type='primary',
                         help='Apply this one input and run the simulator. You can restore the previous inputs.'):
                run_trial(change, model, brief['view'])
            st.caption('Runs the simulator only. Plan A stays saved.' if comparing else
                       'Runs the simulator only. You can restore the previous inputs.')
        else:
            st.caption('Keep or restore the current trial before starting another one.')
        if ai_ready:
            st.caption('DeepSeek V4 Pro explains the risk and selects a test. Identical requests can reuse a prior analysis.')


def order_summary(plans, week, model):
    orders = plans.loc[plans.Week.eq(week)]
    date = week.strftime('%b %d, %Y')
    if not orders.Order_Allowed.any():
        return f'<div class="act-text">For {escape(date)}, the simulation skips replenishment because delivery would fall after the final week.</div>'
    units = orders[UNITS].sum()
    if round(units) == 0:
        return f'<div class="act-text">For {escape(date)}, the simulated {escape(model)} plan calls for no new orders.</div>'
    spend = orders[SPEND].sum()
    budget = orders.Weekly_Purchasing_Budget.iloc[0]
    arrival = orders.Arrival_Week.iloc[0].strftime('%b %d')
    skus = int((orders[UNITS].round() > 0).sum())
    share = f' ({spend / budget:.1%} of the weekly budget)' if budget > 0 else ''
    sub = (f'Across {skus} SKUs, arriving on {arrival} and spending ${spend:,.2f}{share}. '
           f'Simulated {model} plan from the 2017 replay, not a live purchase order.')
    return (f'<div class="act-main"><span class="act-tag">Next step:</span>Order {units:,.0f} units by {escape(week.strftime("%b %d, %Y"))}</div>'
            f'<div class="act-sub">{escape(sub)}</div>')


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


# Streamlit widget keys can only be changed before their widgets are instantiated.
update = st.session_state.pop('scenario_update', None)
if update:
    simulation, change, trial = update
    if simulation['revision'] == ENGINE_REVISION:
        st.session_state[change.key] = simulation['parameters'][change.index]
        st.session_state.applied_simulation = simulation
        if trial:
            st.session_state.trial = trial
        else:
            st.session_state.pop('trial', None)

OBJECTIVES=['Minimize Total Operating Cost','Maximize Fill Rate','Balanced (Pareto)']
OBJECTIVE_SWITCH={'Minimize Total Operating Cost':'Minimize Operating Cost','Maximize Fill Rate':'Maximize Demand Filled','Balanced (Pareto)':'Balanced (best trade-off)'}
results_column=st.container()

with st.sidebar, st.container(key='business_inputs'):
    st.title('Business Inputs', anchor=False)
    objective=st.session_state.get('business_objective','Minimize Total Operating Cost')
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
    budget_mode=field('Weekly Budget','Each week, sum each eligible item’s average units over the preceding four calendar weeks at its estimated purchase cost. Missing weeks contribute zero to this reference. Choose a multiplier or a fixed weekly cap.',
                      ['Multiplier','$/Week'],'budget_unit_tabs',stacked=True)
    budget=1.25
    budget_fixed=None
    if budget_mode=='Multiplier':
        budget=budget_control()
    else:
        budget_fixed=amount('Purchasing Budget ($/Week)', 'budget_fixed', 10000., 100.)
    budget_context=st.empty()
    ref_mean, ref_low, ref_high = reference_spend(ENGINE_REVISION)
    budget_note = f'Replay avg. ${ref_mean/1e3:,.1f}K/wk · range ${ref_low/1e3:,.0f}K–${ref_high/1e3:,.0f}K'
    submitted=st.button('Apply Changes',type='primary',width='stretch',key='apply_changes')
    draft_parameters=(carry,penalty,initial,lead,budget,holding_fixed,penalty_fixed,budget_fixed)

with results_column:
    try:
        applied=st.session_state.get('applied_simulation',{})
        if (not applied or 'plans' not in applied or applied.get('revision')!=ENGINE_REVISION or
                (submitted and applied.get('parameters')!=draft_parameters)):
            with st.spinner('Simulating seven methods with weekly LP optimization…'):
                computed,plans=calculate(draft_parameters,ENGINE_REVISION)
            st.session_state.pop('trial', None)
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

    st.markdown('<div class="app-name">Inventory Model Advisor</div>', unsafe_allow_html=True)
    summary = st.empty()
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
             help=f'Demand filled (fill rate): share of the units customers ordered that could be shipped from stock. '
                  f'Units that could not be shipped count as lost sales. Exact: {row.Fill_Rate:.4%}')
    c.metric('Ending Inventory Value',compact(row.Final_Inventory_Value),
             money_delta(row.Final_Inventory_Value-reference.Final_Inventory_Value),delta_color='off',
             help=f'Exact: ${row.Final_Inventory_Value:,.2f} of stock left at purchase cost; reported separately from operating cost')
    if is_baseline:
        verdict = ('already the best choice for this cost profile' if len(candidates)==1
                   else 'one of the best trade-off options for this cost profile')
        st.markdown(f'<div class="baseline-note">The current simple method, the 4-week average, is {verdict}. '
                    'The cards compare every model against it, so there is no difference to show here.</div>',
                    unsafe_allow_html=True)

    st.markdown('<div class="sec-head"><span class="sec-title">Model Comparison</span></div>',
                unsafe_allow_html=True)
    with st.container(key='comparison'):
        st.radio('Business Objective', OBJECTIVES, index=OBJECTIVES.index(objective), format_func=OBJECTIVE_SWITCH.get,
                 horizontal=True, label_visibility='collapsed', key='business_objective')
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

    st.markdown('<div class="sec-head sec-two"><span class="sec-title">Replenishment Plan</span></div>',
                unsafe_allow_html=True)
    weekly, compare = st.tabs(['Order quantities', 'Compare plans A / B'], key='decision_views', on_change='rerun')
    with weekly:
        model_plans = applied['plans'].loc[applied['plans'].Model.eq(row.Model)]
        render_weekly_plan(model_plans, row.Model, applied['parameters'])
    with compare:
        render_plan_comparison(applied, draft_parameters)

    # Use the same applied rows and week as the visible plan, including after a lead-time change.
    brief = None
    active_week = st.session_state.plan_week
    if compare.open:
        poisson = applied['plans'].loc[applied['plans'].Model.eq(POISSON)]
        saved = st.session_state.get('plan_a')
        if saved and saved['parameters'] != applied['parameters']:
            active_week = st.session_state.compare_week
            sentence = f'<div class="act-text">{escape(comparison_sentence(saved["plans"], poisson, active_week))}</div>'
            brief = advice.comparison_brief(applied, saved, active_week, objective)
        else:
            sentence = order_summary(poisson, st.session_state.plan_week, POISSON)
    else:
        sentence = order_summary(model_plans, st.session_state.plan_week, model_name(row.Model))
        brief = advice.single_brief(applied, row, model_plans, active_week, objective,
                                   engine.BASELINE, candidates.Model.tolist())
    ref = advice.weekly_reference(engine, active_week)
    cap = budget * ref if budget_fixed is None else budget_fixed
    cap_label = f'{budget:g}× budget' if budget_fixed is None else 'Fixed budget'
    if draft_parameters != applied['parameters']:
        cap_label = 'Draft ' + cap_label.lower()
    elif compare.open and brief:
        cap_label = 'Plan B · ' + cap_label
    budget_context.markdown(
        f'<div class="budget-context">'
        f'<div><span>4-week reference · {active_week:%b %d}</span><strong>${ref:,.2f}</strong></div>'
        f'<div><span>{cap_label}</span><strong>${cap:,.2f}</strong></div>'
        f'<span class="budget-avg">{escape(budget_note)}</span></div>',
        unsafe_allow_html=True)
    notice = '<span class="pending">Changes pending · Select Apply Changes to update the plan.</span>' if draft_parameters != applied['parameters'] else ''
    summary.markdown(f'<div class="plan-summary" role="status">{sentence}{notice}</div>',
                     unsafe_allow_html=True)
    pending = draft_parameters != applied['parameters']
    trial = st.session_state.get('trial')
    if trial:
        key = trial['change'].key
        if not pending:
            st.sidebar.markdown(f'<style>.st-key-{key} {{outline:2px solid #526b50;outline-offset:2px;border-radius:10px}}</style>', unsafe_allow_html=True)
        render_trial(trial, applied, pending)
    if brief:
        render_analysis(brief, pending, POISSON if compare.open else row.Model)

    @st.dialog('Methodology', width='medium')
    def methodology():
        st.write('Generate Analysis reuses a matching brief when available. Otherwise it sends the applied inputs and aggregate results to DeepSeek. '
                 'The app calculates the ranking and figures. AI interprets risk and picks a test from permitted inputs. Try Suggested Scenario runs one local simulation and keeps the original settings available to restore. '
                 'The comparison uses Poisson for both plans. Different cost rates require a common basis for a cost ranking.')
        st.write('The simulation replays 26 weeks of DataCo orders from April 3 to September 25, 2017. '
                 'It compares six forecasting models with a four-week moving average.')
        st.write(f'For each model, the simulator uses {engine.N_SCENARIOS} quantiles of past standardized forecast errors '
                 'to build equally weighted demand scenarios for the arrival week. '
                 f'With fewer than {engine.MIN_RESIDUALS} historical errors, it uses the point forecast alone.')
        st.write('Each week, a linear program chooses a nonnegative order quantity for each eligible product '
                 'within the purchasing budget. It minimizes the average holding and unfilled-unit costs across demand scenarios.')
        st.write('Demand filled is the share of recorded units supplied. A best trade-off option has no competitor that improves one measure without worsening the other.')
        st.caption('Selected model windows in weeks · '+', '.join(f'{m} ({engine.selected[m][0]})' for m in engine.MODELS)+'.')
        st.caption('The app uses fixed forecasts. Model selection may overlap the evaluation period, so these results describe historical performance.')
        st.markdown('[Source Colab notebook: inventory optimization](https://colab.research.google.com/drive/1UMvPMdPb4oBt1YX3SUD5DAVW93fVSm3Y)')

    @st.dialog('Assumptions', width='medium')
    def assumptions():
        margin = engine.MARGIN
        unit_cost = 100 * (1 - margin)
        st.write('DataCo supplies order history. Inventory and costs are estimates.')
        st.markdown('**Purchase price per unit**  \n'
                    'For each SKU, we take the median selling price per unit before discounts. '
                    f'The study assumes a **{margin:.2%}** retail gross margin based on [NYU Stern](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/margin.html). '
                    f'That leaves **{1-margin:.2%} of the median price** as the estimated cost to buy one unit.')
        st.markdown('**Purchase spend**  \n'
                    'Multiply each SKU’s order quantity by its estimated purchase price and add across SKUs. '
                    'Weekly spend counts against the budget when orders are placed. The 26-week total sums those weekly amounts.')
        st.markdown(f'<div class="price-example"><strong>Example</strong> · For an item with a $100 median selling price<br>'
                    f'Purchase price per unit = $100 × (1 − {margin:.2%}) = <strong>${unit_cost:.2f}</strong><br>'
                    f'Purchase spend for 10 units = 10 × ${unit_cost:.2f} = <strong>${unit_cost * 10:.2f}</strong></div>',
                    unsafe_allow_html=True)
        st.markdown('**Operating cost** includes only holding costs and penalties for unfilled units. '
                    'Purchase spend is tracked separately. Remaining inventory is an asset valued at estimated purchase prices.')
        with st.expander('Holding costs and unfilled units'):
            st.markdown('**Holding cost**  \nFor each unit left at week-end, multiply its purchase price by the annual holding rate '
                        'and divide by 52. The default annual rate is **15%**.')
            st.markdown('**Cost per unfilled unit**  \nUnit gross profit equals the median selling price minus the estimated purchase price. '
                        'Each unfilled unit incurs **50%** of that profit by default. Unfilled demand does not carry over.')
            st.write('The original study tested four combinations of 15% or 35% annual holding cost and 50% or 100% of unit gross profit. '
                     'In the dashboard you can change either rate or enter a flat amount per unit for that cost.')
        with st.expander('Weekly budget and delivery timing'):
            st.markdown('**Four-week reference**  \nFor each eligible SKU, average recorded units over the preceding four calendar weeks. '
                        'Multiply by the estimated purchase price and sum across SKUs. Missing weeks contribute zero to this average.')
            st.markdown('**Weekly budget**  \nThe study and dashboard default use **1.25×** each week’s reference. '
                        'You can change the multiplier or set a fixed weekly cap. Unused budget expires each week.')
            st.markdown('**Lead time**  \nThe study used **1 week**. The dashboard allows 1–3 weeks. '
                        'The simulation reuses the current forecast through the arrival week. It allows fractional units '
                        'and skips orders that would arrive after the simulation ends.')
        with st.expander('Recorded demand, inventory and product eligibility'):
            st.markdown('**Demand**  \nRecorded order units stand in for demand. A missing product-week leaves demand unknown '
                        'and causes no stock deduction. Demand filled measures the share of recorded units supplied.')
            st.markdown('**Eligibility and pricing**  \nA product becomes eligible after its first recorded week in the model dataset. '
                        'We use DataCo’s `Order Item Product Price` from order lines before the first eligible decision. '
                        'The estimated purchase price stays fixed throughout the simulation. Totals use unrounded prices and quantities.')
            st.markdown('**Starting stock**  \nThe default is **1×** each product’s historical weekly average at entry. '
                        'This average spans all prior calendar weeks in the dataset, with missing weeks contributing zero. '
                        'Unused inventory carries forward without automatic write-offs.')

    with st.container(key='links', horizontal=True, horizontal_alignment='center', gap='medium'):
        if st.button('Methodology', type='tertiary'):
            methodology()
        if st.button('Assumptions', type='tertiary'):
            assumptions()
