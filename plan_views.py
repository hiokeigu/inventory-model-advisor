"""Weekly inventory decisions and comparisons between two Poisson replenishment plans."""

from html import escape
import pandas as pd
import streamlit as st
from labels import model_name


POISSON = 'Poisson Regression'
UNITS = 'Recommended_Order_Quantity'
SPEND = 'Estimated_Purchase_Cost'
PLAN_COLUMNS = {
    'SKU': 'SKU', 'Product_Name': 'Product name', UNITS: 'Order units',
    SPEND: 'Purchase spend', 'Starting_Inventory': 'Starting inventory',
    'Forecast_Demand': 'Forecast demand (this week)',
}


def comparison_summary(results, baseline):
    indexed = results.set_index('Model')
    poisson, reference = indexed.loc[POISSON], indexed.loc[baseline]
    cost = round(poisson.Total_Simulated_Cost - reference.Total_Simulated_Cost, 2)
    units = round(poisson.Unmet_Demand_Units - reference.Unmet_Demand_Units, 2)
    rate = round(100 * (poisson.Fill_Rate - reference.Fill_Rate), 3)
    cost_text = 'the same' if cost == 0 else f'${abs(cost):,.2f} {"lower" if cost < 0 else "higher"}'
    units_text = 'the same number of' if units == 0 else f'{abs(units):,.2f} {"fewer" if units < 0 else "more"}'
    rate_text = f'{rate:+.3f}' if rate else '0.000'
    return (f"Compared with the four-week average, Poisson’s simulated operating cost was {cost_text}. "
            f"It left {units_text} units unfilled (demand-filled difference {rate_text} percentage points).")


def choose_week(weeks, orderable_weeks, key, label):
    options = sorted(pd.Timestamp(w) for w in weeks)
    latest = max((pd.Timestamp(w) for w in orderable_weeks), default=options[-1])
    default_key = key + '_latest_orderable'
    previous = st.session_state.get(default_key)
    current = st.session_state.get(key)
    # Follow the default when lead time changes. Preserve a deliberately inspected older week.
    if current not in options or (current == previous and latest != previous):
        st.session_state[key] = latest
    st.session_state[default_key] = latest
    return st.selectbox(label, options, key=key,
                        format_func=lambda d: d.strftime('%b %d, %Y'))


def sku_details(sku, week, sources):
    """Use decision-time fields for the order. Reveal the matched arrival-week record separately."""
    decision, outcome = {}, {}
    for label, plans in sources.items():
        product = plans.loc[plans.SKU.eq(sku)].set_index('Week')
        if week not in product.index:
            decision[label] = {'Order week': 'SKU not eligible'}
            outcome[label] = {'Coverage': 'SKU not eligible'}
            continue
        row = product.loc[week]
        arrival = row.Arrival_Week

        def units(column):
            value = row[column]
            return '—' if pd.isna(value) else f'{value:,.0f}'

        decision[label] = {
            'Arrival week': arrival.strftime('%b %d, %Y'),
            'Current available stock': units('Starting_Inventory'),
            'Incoming stock from previous orders': units('Scheduled_Inbound_Units'),
            'Expected demand before arrival': units('Forecast_Use_Before_Arrival'),
            'Expected remaining stock at arrival (before this order)': units('Projected_Stock_Before_New_Order'),
            'Forecasted demand range (arrival week)': (
                f'{units("Arrival_Scenario_Min")} – {units("Arrival_Scenario_Max")}' if row.Order_Allowed else '—'),
            'Recommended order quantity': units(UNITS),
            'Stock after this order arrives': (
                f'{row.Projected_Stock_Before_New_Order + row[UNITS]:,.0f}' if row.Order_Allowed else '—'),
            'Estimated unit cost': f'${row.Unit_Purchase_Cost:,.2f}',
            'Estimated purchase cost': f'${row[SPEND]:,.2f}',
        }
        if not row.Order_Allowed or arrival not in product.index:
            outcome[label] = {'Coverage': 'Arrival outside the replay'}
        elif pd.isna(product.loc[arrival, 'Recorded_Order_Units']):
            outcome[label] = {'Coverage': 'No recorded quantity for this SKU-week'}
        else:
            later = product.loc[arrival]
            outcome[label] = {
                'Arrival week': arrival.strftime('%b %d, %Y'),
                'Recorded order units': f'{later.Recorded_Order_Units:,.0f}',
                'Simulated fulfilled units': f'{later.Simulated_Fulfilled_Units:,.0f}',
                'Simulated unfilled units': f'{later.Simulated_Unmet_Units:,.0f}',
            }
    return pd.DataFrame(decision).fillna('—'), pd.DataFrame(outcome).fillna('—')


DETAIL_NOTES = {
    'Expected remaining stock at arrival (before this order)':
        'Current available stock + incoming stock from previous orders - expected demand before arrival, '
        'never below zero. The new order is not added yet.',
    'Stock after this order arrives':
        'Expected remaining stock at arrival + recommended order quantity: the stock level the plan aims for in the '
        'arrival week. Compare it with the forecasted demand range.',
    'Recorded order units':
        'Units customers actually ordered for this SKU in the arrival week, from the DataCo order history. '
        'It was not known when the order was placed; it is used to check the decision afterwards.',
}


def detail_table(frame):
    """Row-label table like st.table, with a hover note on rows listed in DETAIL_NOTES."""
    head = ''.join(f'<th>{escape(str(c))}</th>' for c in frame.columns)
    body = []
    for label, values in frame.iterrows():
        note = DETAIL_NOTES.get(label)
        tip = (f'<span class="tip" tabindex="0" data-tip="{escape(note)}" aria-label="{escape(note)}">?</span>'
               if note else '')
        cells = ''.join(f'<td>{escape(str(v))}</td>' for v in values)
        row_class = ' class="key-row"' if label == 'Recommended order quantity' else ''
        body.append(f'<tr{row_class}><th scope="row">{escape(str(label))}{tip}</th>{cells}</tr>')
    header = f'<thead><tr><th></th>{head}</tr></thead>' if len(frame.columns) > 1 else ''  # one plan: no column label
    st.markdown(f'<table class="detail-table">{header}<tbody>{"".join(body)}</tbody></table>', unsafe_allow_html=True)


def zero_order_reason(sku, week, plans):
    """Why the plan orders nothing for this SKU, or None when it orders something."""
    product = plans.loc[plans.SKU.eq(sku) & plans.Week.eq(week)]
    if product.empty or not product.Order_Allowed.iloc[0] or round(float(product[UNITS].iloc[0])) > 0:
        return None
    row = product.iloc[0]
    left, high = row.Projected_Stock_Before_New_Order, row.Arrival_Scenario_Max
    if left >= high - 1e-9:
        return (f'No order needed: the expected {left:,.0f} units left at arrival already cover '
                f'the high end of the forecast range ({high:,.0f}).')
    weekly = plans.loc[plans.Week.eq(week) & plans.Order_Allowed]
    unspent = weekly.Weekly_Purchasing_Budget.iloc[0] - weekly[SPEND].sum()
    if unspent < weekly.Unit_Purchase_Cost.max() + .005:  # same "budget used up" test as the advice panel
        return 'No order this week: the purchasing budget was spent on SKUs with a higher expected return.'
    return ('No order: at the current settings, the cost of holding extra stock outweighs '
            'the expected cost of a shortfall.')


def product_table(frame, week, sources, key):
    """Keep SKU as the row identity even when the displayed table is sorted or filtered."""
    config = {
        'SKU': st.column_config.Column('SKU', width=58, pinned=True),
        'Product name': st.column_config.TextColumn('Product name', width=160),
    }
    for col in frame.columns:
        if col not in ('SKU', 'Product name'):
            numeric_format = '$%.2f' if 'spend' in col.lower() else '%.0f'  # units shown as whole numbers
            config[col] = st.column_config.NumberColumn(col, format=numeric_format)
    event = st.dataframe(frame, hide_index=True, width='stretch', height='auto',
                         column_config=config, on_select='rerun', selection_mode='single-row', key=key)
    selected = event.selection.rows
    if not selected or selected[0] >= len(frame):
        return
    item = frame.iloc[selected[0]]
    st.markdown(f'**SKU {item["SKU"]} · {item["Product name"]}** · decision on {week:%b %d, %Y}')
    decision, outcome = sku_details(item['SKU'], week, sources)
    detail_table(decision)
    for label, plans in sources.items():
        reason = zero_order_reason(item['SKU'], week, plans)
        if reason:
            st.markdown(f'<div class="zero-note">{escape((label + ": " if len(sources) > 1 else "") + reason)}</div>',
                        unsafe_allow_html=True)
    with st.expander('What happened in the arrival week?'):
        detail_table(outcome)


def render_weekly_plan(plans, model, parameters):
    st.caption(f'{model_name(model)} · simulated decisions from the historical replay, not live purchase orders')
    selectable = plans.loc[plans.Order_Allowed, 'Week'].unique()
    pick, a, b = st.columns([1.1, 1, 1], vertical_alignment='bottom')
    with pick:
        week = choose_week(plans.Week.unique(), selectable, 'plan_week', 'Simulation week')
    plan = plans.loc[plans.Week.eq(week)].sort_values([UNITS, 'SKU'], ascending=[False, True])
    spend = plan[SPEND].sum()
    budget = plan.Weekly_Purchasing_Budget.iloc[0]
    assert spend <= budget + 1e-5
    a.metric('Total Replenishment Units', f'{plan[UNITS].sum():,.0f}')
    b.metric('Estimated Purchase Cost', f'${spend:,.2f}',
             help='Purchase spend for this week sums order units × estimated purchase price across SKUs. '
                  'Select a row for its unit price or open Assumptions for the calculation.')
    if not plan.Order_Allowed.any():
        st.info('An order placed this week would arrive after the replay ends.')
    st.caption(rf'Weekly budget \${budget:,.2f} · unspent \${max(0, budget - spend):,.2f} · units rounded to whole numbers · select a row for SKU details')
    display = plan[list(PLAN_COLUMNS)].rename(columns=PLAN_COLUMNS)
    product_table(display, week, {model: plans}, f'orders_{week:%Y%m%d}_{model}_{hash(parameters)}')
    export = plan.drop(columns=['Recorded_Order_Units', 'Simulated_Fulfilled_Units', 'Simulated_Unmet_Units'])
    export = export.assign(Context='Historical DataCo simulation. Quantities reflect information available at the ordering decision.')
    st.download_button('Download replenishment plan CSV', export.to_csv(index=False),
                       f'replenishment_{week:%Y-%m-%d}_{model.replace(" ", "_")}.csv', 'text/csv',
                       type='tertiary', icon=':material/download:')


def settings(parameters):
    carry, penalty, initial, lead, budget, fixed_holding, fixed_penalty, fixed_budget = parameters
    return {
        'Weekly purchasing budget': f'{budget:g}× reference cost' if fixed_budget is None else f'${fixed_budget:,.2f}/week',
        'Holding cost': f'{carry:.2%}/year' if fixed_holding is None else f'${fixed_holding:,.2f}/unit/week',
        'Cost per unfilled unit': f'{penalty:.2%} of gross profit' if fixed_penalty is None else f'${fixed_penalty:,.2f}/unit',
        'Initial stock': f'{initial:g}× historical average',
        'Lead time': f'{lead} week' if lead == 1 else f'{lead} weeks',
    }


def sku_changes(plan_a, plan_b):
    """Compare identical SKU identities for the selected week, regardless of table order."""
    columns = ['Product_Name', UNITS, SPEND]
    a = plan_a.set_index('SKU', verify_integrity=True)[columns]
    b = plan_b.set_index('SKU', verify_integrity=True)[columns]
    joint = a.join(b, how='outer', lsuffix='_A', rsuffix='_B', validate='one_to_one')
    changes = pd.DataFrame({
        'Product name': joint.Product_Name_A.combine_first(joint.Product_Name_B),
        'Change in units': joint[UNITS + '_B'] - joint[UNITS + '_A'],
        'A units': joint[UNITS + '_A'], 'B units': joint[UNITS + '_B'],
        'A spend': joint[SPEND + '_A'], 'B spend': joint[SPEND + '_B'],
        'Change in spend': joint[SPEND + '_B'] - joint[SPEND + '_A'],
    })
    return changes.sort_values('Change in units', key=lambda s: s.abs(), ascending=False, kind='stable').reset_index()


def compare_table(measures):
    records = []
    for label, a, b, fmt in measures:
        decimals = 3 if fmt == 'rate' else 0 if fmt == 'units' else 2
        factor = 100 if fmt == 'rate' else 1
        prefix = '$' if fmt == 'money' else ''
        suffix = '%' if fmt == 'rate' else ''
        change = round((b - a) * factor, decimals)
        sign = '+' if change > 0 else '−' if change < 0 else ''
        records.append({
            'Measure': label,
            'Plan A': f'{prefix}{a * factor:,.{decimals}f}{suffix}',
            'Plan B': f'{prefix}{b * factor:,.{decimals}f}{suffix}',
            'Change (B − A)': f'{sign}{prefix}{abs(change):,.{decimals}f}{" pp" if fmt == "rate" else ""}',
        })
    table = pd.DataFrame(records).set_index('Measure')

    st.table(table)


def render_plan_comparison(applied, draft_parameters):
    saved = st.session_state.get('plan_a')
    if saved is not None and saved['revision'] != applied['revision']:
        del st.session_state['plan_a']
        saved = None
    current_metric = applied['result'].set_index('Model').loc[POISSON]
    current_plans = applied['plans'].loc[applied['plans'].Model.eq(POISSON)]
    def save_current():
        st.session_state['plan_a'] = {
            'revision': applied['revision'], 'parameters': applied['parameters'],
            'metrics': current_metric.copy(), 'plans': current_plans.copy(),
        }
    pending = draft_parameters != applied['parameters']
    if saved is None:
        st.markdown('**1. Save your starting point**')
        if pending:
            st.markdown('Click **Apply Changes** in the sidebar before saving your new inputs.')
        else:
            st.write('Save the current inputs for this session. Both plans use Poisson Regression.')
        st.button('Save current settings as Plan A', key='save_plan_a', on_click=save_current,
                  type='primary', disabled=pending)
        st.markdown('**2. Create Plan B**  \nChange a business input such as Budget, then click **Apply Changes** to compare the two plans here.')
        return

    ready = saved['parameters'] != applied['parameters']
    if pending and draft_parameters == saved['parameters']:
        guide = 'These edits match Plan A. Choose a different input to compare two plans.'
    elif pending:
        guide = 'Click <b>Apply Changes</b> in the sidebar to ' + ('update' if ready else 'create') + ' Plan B.'
    elif ready:
        guide = '<b>Plan B ready.</b> Compare the results below or apply new inputs to update Plan B.'
    else:
        guide = 'To create <b>Plan B</b>, change an input such as <b>Budget</b> in the sidebar, then click <b>Apply Changes</b>.'
    st.markdown(f'<div class="plan-guide" role="status"><strong class="plan-saved">✓ Plan A saved</strong>'
                f'<span>{guide}</span></div>', unsafe_allow_html=True)
    st.caption('Both plans use Poisson Regression. Plan A stays saved for this session.'
               + (' The comparison still shows your last applied inputs.' if pending and ready else ''))
    with st.container(horizontal=True, gap='medium'):
        if ready:
            st.button('Replace Plan A with current settings', key='save_plan_a', on_click=save_current,
                      type='tertiary', disabled=pending)
        st.button('Clear Plan A', key='clear_plan_a', on_click=st.session_state.pop, args=('plan_a', None),
                  type='tertiary')
    if not ready:
        return

    assumptions = pd.DataFrame({'Plan A': settings(saved['parameters']), 'Plan B': settings(applied['parameters'])})
    different = assumptions['Plan A'].ne(assumptions['Plan B'])
    if different.any():
        st.table(assumptions.loc[different])
    if different[['Holding cost', 'Cost per unfilled unit']].any():
        st.caption('Each plan’s operating cost uses its own cost rates.')

    a, b = saved['metrics'], current_metric
    full_a, full_b = saved['plans'], current_plans
    st.markdown('**26-week performance**')
    compare_table([
        ('Simulated operating cost', a.Total_Simulated_Cost, b.Total_Simulated_Cost, 'money'),
        ('Demand filled', a.Fill_Rate, b.Fill_Rate, 'rate'),
        ('Unfilled units', a.Unmet_Demand_Units, b.Unmet_Demand_Units, 'units'),
        ('Purchase spend', full_a[SPEND].sum(), full_b[SPEND].sum(), 'money'),
        ('Ending inventory value', a.Final_Inventory_Value, b.Final_Inventory_Value, 'money'),
    ])
    st.markdown('**Selected-week orders**')
    orderable = set(full_a.loc[full_a.Order_Allowed, 'Week']) & set(full_b.loc[full_b.Order_Allowed, 'Week'])
    with st.columns([1, 2])[0]:
        week = choose_week(full_b.Week.unique(), orderable, 'compare_week', 'Order week to compare')
    wa = full_a.loc[full_a.Week.eq(week)]
    wb = full_b.loc[full_b.Week.eq(week)]
    compare_table([
        ('Weekly budget', wa.Weekly_Purchasing_Budget.iloc[0], wb.Weekly_Purchasing_Budget.iloc[0], 'money'),
        ('Order units', wa[UNITS].sum(), wb[UNITS].sum(), 'units'),
        ('Purchase spend', wa[SPEND].sum(), wb[SPEND].sum(), 'money'),
    ])
    closed = [label for label, frame in [('A', wa), ('B', wb)] if not frame.Order_Allowed.any()]
    if closed:
        st.caption(f'Arrival is outside the replay for plan {" and ".join(closed)}.')
    changes = sku_changes(wa, wb)
    mask = changes['Change in units'].abs().gt(1e-6) | changes['Change in units'].isna()
    count = int(mask.sum())
    if count:
        st.caption(f'{count} SKUs have different orders, largest changes first. Select a row for details.')
    else:
        st.info('The two plans have the same order quantities for this week.')
    all_rows = st.checkbox('Include unchanged SKUs', key='include_unchanged',
                           help='Also list SKUs that Plan A and Plan B order in the same quantity this week. '
                                'They are hidden by default so the table shows only what changed.')
    visible = changes if all_rows else changes.loc[mask]
    if not visible.empty:
        identity = hash((saved['parameters'], applied['parameters'], all_rows))
        product_table(visible, week, {'Plan A': full_a, 'Plan B': full_b}, f'changes_{week:%Y%m%d}_{identity}')
    export = changes.assign(Week=week, Model=POISSON,
                            Plan_A_Weekly_Budget=wa.Weekly_Purchasing_Budget.iloc[0],
                            Plan_B_Weekly_Budget=wb.Weekly_Purchasing_Budget.iloc[0])
    st.download_button('Download weekly plan comparison CSV', export.to_csv(index=False),
                       f'poisson_plan_comparison_{week:%Y-%m-%d}.csv', 'text/csv',
                       type='tertiary', icon=':material/download:')
