"""Model comparison charts. Display only: no simulation callbacks."""
import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
from theme import COLORS
from labels import model_name

GREY = '#c3c9c1'
FONT = 'Source Sans Pro, Source Sans 3, system-ui, sans-serif'


def _frame(result, recommended, baseline):
    f = result[['Model', 'Total_Simulated_Cost', 'Fill_Rate', 'Final_Inventory_Value', 'Pareto']].copy()
    f['Display'] = f.Model.map(model_name)
    f['Role'] = np.where(f.Model.isin(recommended), 'Recommended', 'Other')
    f['Best trade-off'] = f.Pareto.map({True: 'Yes', False: 'No'})
    base = f.set_index('Model').loc[baseline]
    f['dCost'] = f.Total_Simulated_Cost - base.Total_Simulated_Cost
    f['dFill'] = 100 * (f.Fill_Rate - base.Fill_Rate)
    return f


def _tooltip():
    return [alt.Tooltip('Display:N', title='Model'),
            alt.Tooltip('Total_Simulated_Cost:Q', title='Operating cost', format='$,.2f'),
            alt.Tooltip('Fill_Rate:Q', title='Demand filled', format='.2%'),
            alt.Tooltip('Final_Inventory_Value:Q', title='Ending inventory value', format='$,.2f'),
            alt.Tooltip('Best trade-off:N')]


def _style(chart):
    return (chart.configure_view(strokeWidth=0)
                 .configure(font=FONT, background='transparent')
                 .configure_axis(labelColor=COLORS['muted'], titleColor=COLORS['muted'], titleFontWeight='normal',
                                 labelFontSize=12, titleFontSize=12, domain=False, ticks=False,
                                 gridColor=COLORS['rule']))


def ranked_chart(f, objective):
    """One row per model. Left: a bar for the extra operating cost over the cheapest model, drawn from zero.
    Right: a dot for demand filled on a zoomed scale (dots read by position, so the scale need not start at zero)."""
    by_fill = objective == 'Maximize Fill Rate'
    order = f.sort_values('Fill_Rate' if by_fill else 'Total_Simulated_Cost', ascending=not by_fill).Model.tolist()
    f = f.assign(Name=f.Display + np.where(f.Pareto, '  ◆', ''),
                 Extra=f.Total_Simulated_Cost - f.Total_Simulated_Cost.min(), Zero=0.0)
    f['CostLabel'] = np.where(f.Extra < .005, 'Lowest · $' + f.Total_Simulated_Cost.map('{:,.0f}'.format),
                              '+$' + f.Extra.map('{:,.0f}'.format) + '  ($' + f.Total_Simulated_Cost.map('{:,.0f}'.format) + ')')
    names = [f.set_index('Model').loc[m, 'Name'] for m in order]
    y = alt.Y('Name:N', sort=names, title=None, axis=alt.Axis(labelFontSize=13, labelColor=COLORS['text'], labelLimit=230, labelPadding=10))
    y_hidden = alt.Y('Name:N', sort=names, title=None, axis=None)
    color = alt.Color('Role:N', scale=alt.Scale(domain=['Recommended', 'Other'], range=[COLORS['primary'], GREY]), legend=None)
    text_color = alt.condition(alt.datum.Role == 'Recommended', alt.value(COLORS['text']), alt.value(COLORS['muted']))
    base = alt.Chart(f).properties(height=34 * len(f))
    guide = base.mark_rule(color=COLORS['rule'], strokeWidth=1)

    top = max(f.Extra.max(), 1)
    cost_scale = alt.Scale(domain=[0, top * 1.6], nice=False)
    cost_x = alt.X('Extra:Q', title='Extra operating cost vs the cheapest model', scale=cost_scale,
                   axis=alt.Axis(format='$,.0f', tickCount=4, grid=True))
    bars = base.mark_bar(height=16, cornerRadiusEnd=8).encode(
        x=alt.X('Zero:Q', scale=cost_scale), x2='Extra:Q', y=y, color=color, tooltip=_tooltip())
    cost_text = base.mark_text(align='left', dx=8, fontSize=12).encode(x=cost_x, y=y, text='CostLabel:N', color=text_color)
    cost = guide.encode(y=y) + bars + cost_text

    lo, hi = f.Fill_Rate.min(), f.Fill_Rate.max()
    pad = max((hi - lo) * .15, .0003)
    fill_x = alt.X('Fill_Rate:Q', title='Demand filled', scale=alt.Scale(domain=[lo - pad, hi + pad * 3.5], nice=False),
                   axis=alt.Axis(format='.1%', tickCount=4, grid=True))
    dot = base.mark_circle(size=170, opacity=1, stroke='white', strokeWidth=1.5).encode(x=fill_x, y=y_hidden, color=color, tooltip=_tooltip())
    fill_text = base.mark_text(align='left', dx=11, fontSize=12).encode(
        x=fill_x, y=y_hidden, text=alt.Text('Fill_Rate:Q', format='.2%'), color=text_color)
    fill = guide.encode(y=y_hidden) + dot + fill_text

    return _style(cost), _style(fill)


def quadrant_chart(f, baseline):
    """Each model relative to the four-week baseline: cheaper is left, better service is up."""
    xr = max(f.dCost.abs().max() * 1.25, 1)
    yr = max(f.dFill.abs().max() * 1.35, .01)
    xs = alt.Scale(domain=[-xr, xr], nice=False)
    ys = alt.Scale(domain=[-yr, yr], nice=False)
    # Four sections, each named for what landing there means against the 4-week average.
    quads = pd.DataFrame([
        dict(x=-xr, x2=0, y=0, y2=yr, fill='#f7f8f5', lx=-xr * .97, ly=yr * .95, align='left',
             head='Better on both', sub='Cheaper and fills more demand'),
        dict(x=0, x2=xr, y=0, y2=yr, fill='#ffffff', lx=xr * .97, ly=yr * .95, align='right',
             head='Trade-off', sub='Fills more demand, but costs more'),
        dict(x=-xr, x2=0, y=-yr, y2=0, fill='#ffffff', lx=-xr * .97, ly=-yr * .70, align='left',
             head='Trade-off', sub='Cheaper, but fills less demand'),
        dict(x=0, x2=xr, y=-yr, y2=0, fill='#f7f8f5', lx=xr * .97, ly=-yr * .70, align='right',
             head='Worse on both', sub='Costs more and fills less demand'),
    ])
    shade = alt.Chart(quads).mark_rect(opacity=.8).encode(
        x=alt.X('x:Q', scale=xs), x2='x2:Q', y=alt.Y('y:Q', scale=ys), y2='y2:Q', color=alt.Color('fill:N', scale=None))
    qlabel = alt.layer(*[
        alt.Chart(quads.iloc[[i]]).mark_text(fontSize=12, fontWeight=600, color=COLORS['text'], align=q['align'], baseline='top').encode(
            x=alt.X('lx:Q', scale=xs), y=alt.Y('ly:Q', scale=ys), text='head:N')
        + alt.Chart(quads.iloc[[i]]).mark_text(fontSize=11, color=COLORS['muted'], align=q['align'], baseline='top', dy=16).encode(
            x=alt.X('lx:Q', scale=xs), y=alt.Y('ly:Q', scale=ys), text='sub:N')
        for i, q in quads.iterrows()])
    axes = alt.Chart(pd.DataFrame({'v': [0]}))
    zero_x = axes.mark_rule(color=COLORS['border'], strokeWidth=1.2).encode(x=alt.X('v:Q', scale=xs))
    zero_y = axes.mark_rule(color=COLORS['border'], strokeWidth=1.2).encode(y=alt.Y('v:Q', scale=ys))

    # Place labels one by one, top to bottom; a label moves down until it clears every label already placed.
    pts = f.copy()
    pts['side'] = np.where(pts.dCost > xr * .45, -1, 1)
    unit_x = xr * 2 / 820           # data units per pixel across the plot
    step = yr * 2 / 330 * 16        # one text line in data units
    pts['x0'] = pts.dCost + pts.side * xr * .07
    pts['w'] = pts.Display.str.len() * 6.6 * unit_x
    pts['lo'] = np.where(pts.side > 0, pts.x0, pts.x0 - pts.w)
    pts['hi'] = pts['lo'] + pts['w']
    pts['ly'] = pts.dFill
    placed = [(d - unit_x * 9, d + unit_x * 9, v) for d, v in zip(pts.dCost, pts.dFill)]  # dots are obstacles too
    for i in pts.sort_values('dFill', ascending=False).index:
        y = pts.at[i, 'dFill']
        lo, hi = pts.at[i, 'lo'], pts.at[i, 'hi']
        while any(lo < h + unit_x * 6 and l < hi + unit_x * 6 and abs(y - py) < step * .9 for l, h, py in placed):
            y -= step / 2
        pts.at[i, 'ly'] = y
        placed.append((lo, hi, y))
    x = alt.X('dCost:Q', scale=xs, title=['Operating cost vs 4-week average', '← cheaper  ·  more expensive →'], axis=alt.Axis(format='+$,.0f', tickCount=5, grid=False))
    y = alt.Y('dFill:Q', scale=ys, title=['Demand filled vs 4-week avg (pp)', '← less  ·  more →'], axis=alt.Axis(format='+.2f', tickCount=5, grid=False))
    color = alt.Color('Role:N', scale=alt.Scale(domain=['Recommended', 'Other'], range=[COLORS['primary'], '#9aa59a']), legend=None)
    dots = alt.Chart(pts).mark_circle(size=170, opacity=1, stroke='white', strokeWidth=1.5).encode(x=x, y=y, color=color, tooltip=_tooltip())
    leader = alt.Chart(pts).mark_rule(strokeWidth=.8, color=GREY).encode(x='dCost:Q', y='dFill:Q', x2='lx:Q', y2='ly:Q').transform_calculate(lx=f'datum.dCost + datum.side * {xr*.06}')
    label_color = alt.condition(alt.datum.Role == 'Recommended', alt.value(COLORS['text']), alt.value(COLORS['muted']))
    labels = alt.layer(*[
        alt.Chart(pts.loc[pts.side.eq(side)]).mark_text(align=align, dx=0, fontSize=12).encode(
            x=alt.X('lx:Q', scale=xs), y=alt.Y('ly:Q', scale=ys), text='Display:N', color=label_color
        ).transform_calculate(lx=f'datum.dCost + {side * xr * .07}')
        for side, align in [(1, 'left'), (-1, 'right')] if pts.side.eq(side).any()])
    chart = alt.layer(shade, qlabel, zero_x, zero_y, leader, dots, labels).properties(height=330)
    return _style(chart)


def render_model_chart(result, recommended, inspected, objective='Minimize Total Operating Cost', baseline='4-Week Moving Average Baseline'):
    """Ranked view for the cost and service objectives; trade-off quadrant for Balanced (Pareto)."""
    f = _frame(result, recommended, baseline)
    if objective == 'Balanced (Pareto)':
        st.caption('*Each dot is one model, compared with the 4-week average at the center · green: best trade-off options · hover for details*')
        st.altair_chart(quadrant_chart(f, baseline), width='stretch', theme=None)
    else:
        st.caption('*Green: recommended · ◆ best trade-off · hover a row for details*')
        cost, fill = ranked_chart(f, objective)
        left, right = st.columns([1.7, 1], gap='medium')
        left.altair_chart(cost, width='stretch', theme=None)
        right.altair_chart(fill, width='stretch', theme=None)
