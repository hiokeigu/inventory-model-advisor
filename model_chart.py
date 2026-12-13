"""Model comparison charts. Display only: no simulation callbacks."""
import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
from theme import COLORS

GREY = '#c3c9c1'
FONT = 'Source Sans Pro, Source Sans 3, system-ui, sans-serif'


def _frame(result, recommended, baseline):
    f = result[['Model', 'Total_Simulated_Cost', 'Fill_Rate', 'Final_Inventory_Value', 'Pareto']].copy()
    f['Role'] = np.where(f.Model.isin(recommended), 'Recommended', 'Other')
    f['Pareto efficient'] = f.Pareto.map({True: 'Yes', False: 'No'})
    base = f.set_index('Model').loc[baseline]
    f['dCost'] = f.Total_Simulated_Cost - base.Total_Simulated_Cost
    f['dFill'] = 100 * (f.Fill_Rate - base.Fill_Rate)
    return f


def _tooltip():
    return [alt.Tooltip('Model:N'),
            alt.Tooltip('Total_Simulated_Cost:Q', title='Operating cost', format='$,.2f'),
            alt.Tooltip('Fill_Rate:Q', title='Fill rate', format='.2%'),
            alt.Tooltip('Final_Inventory_Value:Q', title='Ending inventory value', format='$,.2f'),
            alt.Tooltip('Pareto efficient:N')]


def _style(chart):
    return (chart.configure_view(strokeWidth=0)
                 .configure(font=FONT, background='transparent')
                 .configure_axis(labelColor=COLORS['muted'], titleColor=COLORS['muted'], titleFontWeight='normal',
                                 labelFontSize=12, titleFontSize=12, domain=False, ticks=False,
                                 gridColor=COLORS['rule']))


def ranked_chart(f, objective):
    """One row per model: operating cost bar on the left, fill-rate lollipop on the right."""
    by_fill = objective == 'Maximize Fill Rate'
    order = f.sort_values('Fill_Rate' if by_fill else 'Total_Simulated_Cost', ascending=not by_fill).Model.tolist()
    f = f.assign(Name=f.Model.where(f.Pareto, f.Model) + np.where(f.Pareto, '  ◆', ''))
    names = [f.set_index('Model').loc[m, 'Name'] for m in order]
    y = alt.Y('Name:N', sort=names, title=None, axis=alt.Axis(labelFontSize=13, labelColor=COLORS['text'], labelLimit=230, labelPadding=10))
    color = alt.Color('Role:N', scale=alt.Scale(domain=['Recommended', 'Other'], range=[COLORS['primary'], GREY]), legend=None)
    row_h = 34
    base = alt.Chart(f).properties(height=row_h * len(f))

    cmax = f.Total_Simulated_Cost.max()
    # Reserve room for the dollar label even when the sidebar is open.
    cost_x = alt.X('Total_Simulated_Cost:Q', title='Operating cost',
                   scale=alt.Scale(domain=[0, cmax], rangeMax=alt.ExprRef(expr='width - 68')),
                   axis=alt.Axis(format='$,.0f', tickCount=3, grid=True))
    bars = base.mark_bar(height=16, cornerRadiusEnd=8).encode(x=cost_x, y=y, color=color, tooltip=_tooltip())
    cost_text = base.mark_text(align='left', dx=6, fontSize=12).encode(
        x=cost_x, y=y, text=alt.Text('Total_Simulated_Cost:Q', format='$,.0f'),
        color=alt.condition(alt.datum.Role == 'Recommended', alt.value(COLORS['text']), alt.value(COLORS['muted'])))
    cost = (bars + cost_text)

    lo, hi = f.Fill_Rate.min(), f.Fill_Rate.max()
    pad = max((hi - lo) * .38, .0005)
    fill_x = alt.X('Fill_Rate:Q', title='Fill rate', scale=alt.Scale(domain=[lo - pad, hi + pad], nice=False),
                   axis=alt.Axis(format='.1%', tickCount=4, grid=True))
    y_hidden = alt.Y('Name:N', sort=names, title=None, axis=None)
    stem = base.mark_rule(strokeWidth=2).encode(x=alt.X('lo:Q', scale=alt.Scale(domain=[lo - pad, hi + pad], nice=False)), x2='Fill_Rate:Q', y=y_hidden, color=color).transform_calculate(lo=str(lo - pad))
    dot = base.mark_circle(size=150, opacity=1, stroke='white', strokeWidth=1.5).encode(x=fill_x, y=y_hidden, color=color, tooltip=_tooltip())
    fill_text = base.mark_text(align='left', dx=10, fontSize=12).encode(
        x=fill_x, y=y_hidden, text=alt.Text('Fill_Rate:Q', format='.2%'),
        color=alt.condition(alt.datum.Role == 'Recommended', alt.value(COLORS['text']), alt.value(COLORS['muted'])))
    fill = (stem + dot + fill_text)

    return _style(cost), _style(fill)


def quadrant_chart(f, baseline):
    """Each model relative to the four-week baseline: cheaper is left, better service is up."""
    xr = max(f.dCost.abs().max() * 1.25, 1)
    yr = max(f.dFill.abs().max() * 1.35, .01)
    xs = alt.Scale(domain=[-xr, xr], nice=False)
    ys = alt.Scale(domain=[-yr, yr], nice=False)
    quads = pd.DataFrame([
        dict(x=-xr, x2=0, y=0, y2=yr, fill=COLORS['highlight'], label='Cheaper · better service', lx=-xr * .97, ly=yr * .9, align='left'),
        dict(x=0, x2=xr, y=-yr, y2=0, fill='#f6efec', label='Costlier · worse service', lx=xr * .97, ly=-yr * .9, align='right'),
    ])
    shade = alt.Chart(quads).mark_rect(opacity=.75).encode(
        x=alt.X('x:Q', scale=xs), x2='x2:Q', y=alt.Y('y:Q', scale=ys), y2='y2:Q', color=alt.Color('fill:N', scale=None))
    qlabel = (alt.Chart(quads.iloc[[0]]).mark_text(fontSize=11, color=COLORS['muted'], fontStyle='italic', align='left').encode(
                  x=alt.X('lx:Q', scale=xs), y=alt.Y('ly:Q', scale=ys), text='label:N')
              + alt.Chart(quads.iloc[[1]]).mark_text(fontSize=11, color=COLORS['muted'], fontStyle='italic', align='right').encode(
                  x=alt.X('lx:Q', scale=xs), y=alt.Y('ly:Q', scale=ys), text='label:N'))
    axes = alt.Chart(pd.DataFrame({'v': [0]}))
    zero_x = axes.mark_rule(color=COLORS['border'], strokeWidth=1.2).encode(x=alt.X('v:Q', scale=xs))
    zero_y = axes.mark_rule(color=COLORS['border'], strokeWidth=1.2).encode(y=alt.Y('v:Q', scale=ys))

    # Place labels with a simple vertical separation so close points do not overprint.
    pts = f.copy()
    pts['ly'] = pts.dFill
    step = yr * 2 / 330 * 16
    for _ in range(40):
        order = pts.sort_values('ly').index.tolist()
        moved = False
        for a, b in zip(order, order[1:]):
            if abs(pts.at[a, 'dCost'] - pts.at[b, 'dCost']) < xr * .5 and pts.at[b, 'ly'] - pts.at[a, 'ly'] < step:
                shift = (step - (pts.at[b, 'ly'] - pts.at[a, 'ly'])) / 2
                pts.at[a, 'ly'] -= shift; pts.at[b, 'ly'] += shift; moved = True
        if not moved:
            break
    x = alt.X('dCost:Q', scale=xs, title='Operating cost vs 4-week average (left is cheaper)', axis=alt.Axis(format='+$,.0f', tickCount=5, grid=False))
    y = alt.Y('dFill:Q', scale=ys, title='Fill rate vs 4-week average (pp)', axis=alt.Axis(format='+.2f', tickCount=5, grid=False))
    color = alt.Color('Role:N', scale=alt.Scale(domain=['Recommended', 'Other'], range=[COLORS['primary'], '#9aa59a']), legend=None)
    dots = alt.Chart(pts).mark_circle(size=170, opacity=1, stroke='white', strokeWidth=1.5).encode(x=x, y=y, color=color, tooltip=_tooltip())
    leader = alt.Chart(pts).mark_rule(strokeWidth=.8, color=GREY).encode(x='dCost:Q', y='dFill:Q', x2='lx:Q', y2='ly:Q').transform_calculate(lx=f'datum.dCost + {xr*.06}')
    labels = alt.Chart(pts).mark_text(align='left', dx=0, fontSize=12).encode(
        x=alt.X('lx:Q', scale=xs), y=alt.Y('ly:Q', scale=ys), text='Model:N',
        color=alt.condition(alt.datum.Role == 'Recommended', alt.value(COLORS['text']), alt.value(COLORS['muted']))).transform_calculate(lx=f'datum.dCost + {xr*.07}')
    chart = alt.layer(shade, qlabel, zero_x, zero_y, leader, dots, labels).properties(height=330)
    return _style(chart)


def render_model_chart(result, recommended, inspected, objective='Minimize Total Operating Cost', baseline='4-Week Moving Average Baseline'):
    """Ranked view for the cost and service objectives; trade-off quadrant for Balanced (Pareto)."""
    f = _frame(result, recommended, baseline)
    if objective == 'Balanced (Pareto)':
        st.caption('*Each model relative to the four-week moving average at the origin · green: Pareto candidates · hover for details*')
        st.altair_chart(quadrant_chart(f, baseline), width='stretch', theme=None)
    else:
        st.caption('*Green: recommended · ◆ Pareto-efficient · hover a row for details*')
        cost, fill = ranked_chart(f, objective)
        left, right = st.columns([1.7, 1], gap='medium')
        left.altair_chart(cost, width='stretch', theme=None)
        right.altair_chart(fill, width='stretch', theme=None)
