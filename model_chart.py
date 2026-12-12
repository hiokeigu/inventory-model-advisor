"""Cost vs. fill-rate chart of the seven methods, with the Pareto frontier. Display only: no simulation callbacks."""
import altair as alt
import pandas as pd
import streamlit as st
from theme import COLORS


def render_model_chart(result, recommended, inspected):
    frame = result[['Model', 'Total_Simulated_Cost', 'Fill_Rate', 'Final_Inventory_Value', 'Pareto']].copy()
    frame['Role'] = frame.Model.map(lambda m: 'Recommended' if m in recommended else 'Other')
    frame['Pareto efficient'] = frame.Pareto.map({True: 'Yes', False: 'No'})
    frame['Shown'] = frame.Model.eq(inspected)
    # Label the frontier and recommended models; the tightly clustered others are identified on hover.
    frame['Label'] = frame.Model.where(frame.Pareto | frame.Model.isin(recommended), '')
    frontier = frame.loc[frame.Pareto].sort_values('Total_Simulated_Cost')

    cost_pad = (frame.Total_Simulated_Cost.max() - frame.Total_Simulated_Cost.min()) * .12 or 1
    fill_pad = (frame.Fill_Rate.max() - frame.Fill_Rate.min()) * .18 or .001
    x = alt.X('Total_Simulated_Cost:Q', title='Total operating cost (lower is better)',
              scale=alt.Scale(domain=[frame.Total_Simulated_Cost.min() - cost_pad, frame.Total_Simulated_Cost.max() + cost_pad]),
              axis=alt.Axis(format='$,.0f', grid=True, gridColor=COLORS['rule'], tickCount=6))
    y = alt.Y('Fill_Rate:Q', title='Fill rate (higher is better)',
              scale=alt.Scale(domain=[frame.Fill_Rate.min() - fill_pad, frame.Fill_Rate.max() + fill_pad]),
              axis=alt.Axis(format='.2%', grid=True, gridColor=COLORS['rule'], tickCount=5))
    tooltip = [alt.Tooltip('Model:N'),
               alt.Tooltip('Total_Simulated_Cost:Q', title='Operating cost', format='$,.2f'),
               alt.Tooltip('Fill_Rate:Q', title='Fill rate', format='.2%'),
               alt.Tooltip('Final_Inventory_Value:Q', title='Ending inventory value', format='$,.2f'),
               alt.Tooltip('Pareto efficient:N')]

    hover = alt.selection_point(fields=['Model'], on='pointerover', empty=False)
    line = alt.Chart(frontier).mark_line(strokeDash=[5, 4], strokeWidth=1.6, color=COLORS['accent']).encode(x=x, y=y)
    points = alt.Chart(frame).mark_circle(stroke='white', strokeWidth=1.5, opacity=1).encode(
        x=x, y=y, tooltip=tooltip,
        color=alt.Color('Role:N', scale=alt.Scale(domain=['Recommended', 'Other'], range=[COLORS['primary'], '#b9bfb8']), legend=None),
        size=alt.condition(hover, alt.value(320), alt.value(170)),
    ).add_params(hover)
    ring = alt.Chart(frame.loc[frame.Shown]).mark_circle(size=560, fillOpacity=0, stroke=COLORS['primary'], strokeWidth=1.5).encode(x=x, y=y)
    labels = alt.Chart(frame).mark_text(align='left', dx=11, dy=-9, fontSize=12, color=COLORS['text']).encode(x=x, y=y, text='Label:N')
    hover_label = alt.Chart(frame).mark_text(align='left', dx=11, dy=-9, fontSize=12, fontWeight='bold', color=COLORS['text']).encode(
        x=x, y=y, text=alt.condition(hover, 'Model:N', alt.value('')))

    chart = (alt.layer(line, points, ring, labels, hover_label)
             .properties(height=330, background='transparent')
             .configure_view(strokeWidth=0)
             .configure_axis(labelColor=COLORS['muted'], titleColor=COLORS['muted'], titleFontWeight='normal',
                             labelFontSize=11, titleFontSize=12, domainColor=COLORS['border'], tickColor=COLORS['border'])
             .interactive())  # drag to pan, scroll or pinch to zoom, double-click to reset
    st.altair_chart(chart, width='stretch', theme=None)
    st.caption('Dashed line: Pareto frontier · filled: recommended · ring: model shown above · '
               'hover for details, drag to pan, scroll to zoom, double-click to reset')
