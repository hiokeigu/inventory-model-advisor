"""Run with .venv/bin/python verify_ui.py from this folder."""
from unittest.mock import patch
from labels import objective_name
from datetime import timedelta
from streamlit.testing.v1 import AppTest
from scipy.optimize import linprog

with patch('scipy.optimize.linprog', wraps=linprog) as optimizer:
    app=AppTest.from_file('app.py', default_timeout=120).run()
    def healthy():
        assert not app.exception, app.exception
        assert not app.error, [x.value for x in app.error]
        assert len(app.metric)==5
    healthy()
    assert [t.label for t in app.tabs][:2]==['Graph','Table']
    assert [t.value for t in app.sidebar.title]==['Business Inputs']
    assert any('Inventory Model Advisor' in m.value for m in app.main.markdown)
    assert not app.main.title
    assert not any('DataCo historical simulation' in x.value for x in app.markdown)
    assert app.metric[0].value=='$17.7K'  # compact card; exact value is in the card's help tooltip
    assert '$17,734.61' in app.metric[0].help
    assert app.metric[1].value=='99.02%'
    assert app.selectbox(key='lead_time_weekly').options==['1 week','2 weeks','3 weeks']
    last_week=app.session_state.applied_simulation['plans'].Week.max()
    count=optimizer.call_count
    def summary():
        return next(item.value for item in app.markdown if 'class="plan-summary"' in item.value)
    original = summary()
    assert app.metric[3].value in original and app.metric[4].value in original
    assert 'Poisson Regression' in original and 'weekly budget' in original
    assert [slider.key for slider in app.slider]==['budget_multiplier_slider']
    for key, draft in [('holding_percent', 35.), ('penalty_percent', 100.),
                       ('current_inventory', 1.5), ('budget_multiplier', .75)]:
        value = app.number_input(key=key).value
        if key=='budget_multiplier':
            app.slider(key='budget_multiplier_slider').set_value(draft).run()
        else:
            app.number_input(key=key).set_value(draft).run()
        assert app.number_input(key=key).value == draft
        assert 'Changes pending' in summary() and app.metric[3].value in summary()
        app.number_input(key=key).set_value(value).run()
        assert summary()==original
    for value in (.73, 3.25, 1.25):
        app.number_input(key='budget_multiplier').set_value(value).run()
        assert app.slider(key='budget_multiplier_slider').value==value
    assert optimizer.call_count==count
    app.selectbox(key='plan_week').set_value(last_week).run()
    assert 'skips replenishment' in summary()
    app.selectbox(key='plan_week').set_value(last_week-timedelta(weeks=1)).run()
    assert summary()==original
    for objective in ['Maximize Fill Rate','Balanced (Pareto)','Minimize Total Operating Cost']:
        app.radio[0].set_value(objective).run()
        healthy()
        assert app.radio(key='business_objective').value==objective  # stored value unchanged
        assert any('Model Comparison' in m.value for m in app.main.markdown)
        assert app.metric[3].value in summary() and app.metric[4].value in summary()
        assert optimizer.call_count==count
    app.button(key='apply_changes').click().run()
    assert optimizer.call_count==count, 'Unchanged Apply must not optimize'
    for lead in [2,3,1]:
        before=optimizer.call_count
        app.selectbox(key='lead_time_weekly').set_value(lead).run()
        assert optimizer.call_count==before
        app.button(key='apply_changes').click().run()
        healthy()
        assert app.session_state.applied_simulation['parameters'][3]==lead
        assert app.selectbox(key='plan_week').value==last_week-timedelta(weeks=lead)
    # Each non-default unit mode, independently applied.
    for key, value, position in [
        ('holding_unit_tabs','$/Unit/Week',5),
        ('penalty_unit_tabs','$/Unit',6),
        ('budget_unit_tabs','$/Week',7),
    ]:
        before=optimizer.call_count
        app.session_state[key]=value
        app.run()
        healthy()
        field = ['holding_fixed','penalty_fixed','budget_fixed'][position-5]
        amount = app.number_input(key=field).value
        assert len(app.slider)==(0 if field=='budget_fixed' else 1)
        app.number_input(key=field).set_value(amount*2).run()
        assert app.number_input(key=field).value==amount*2
        app.number_input(key=field).set_value(amount).run()
        assert app.number_input(key=field).value==amount
        assert optimizer.call_count==before
        app.button(key='apply_changes').click().run()
        healthy()
        assert optimizer.call_count>before
        assert app.session_state.applied_simulation['parameters'][position] is not None
    before=optimizer.call_count
    app.number_input(key='current_inventory').set_value(1.5).run()
    assert optimizer.call_count==before
    app.button(key='apply_changes').click().run()
    healthy()
    assert optimizer.call_count>before
    assert app.session_state.applied_simulation['parameters'][2]==1.5
print('PASS: weekly summary, closed week, seven numeric modes and a single budget slider, three lead times, immediate objectives and Apply-only optimization.')
