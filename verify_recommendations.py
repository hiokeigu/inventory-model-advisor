"""Offline regression checks. Mock the HTTP boundary, including when a developer has a key."""
import json
import os
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
import streamlit as st
from streamlit.testing.v1 import AppTest
import engine
import recommendations as rec
import scenarios


def row(cost, fill):
    return SimpleNamespace(Total_Simulated_Cost=cost, Fill_Rate=fill)


def expect_error(fn, *args):
    try:
        fn(*args)
    except rec.AnalysisError:
        return
    raise AssertionError('Invalid response was accepted')


def test_rules():
    a, b = row(100, .96), row(120, .98)
    assert rec.compare_decision(rec.COST, a, b, True) == 'Plan A'
    assert rec.compare_decision(rec.SERVICE, a, b, True) == 'Plan B'
    assert rec.compare_decision(rec.BALANCED, a, b, True) == 'Trade-off'
    assert rec.compare_decision(rec.BALANCED, a, a, True) == 'Tie'
    assert rec.compare_decision(rec.BALANCED, a, row(100, .99), True) == 'Plan B'
    assert rec.compare_decision(rec.COST, a, b, False) == 'Align cost assumptions'
    assert rec.compare_decision(rec.BALANCED, a, b, False) == 'Align cost assumptions'
    assert rec.compare_decision(rec.SERVICE, a, b, False) == 'Plan B'
    assert 'previous settings' in rec.trial_outcome(rec.COST, 104.28, -.042)
    assert 'cuts cost' in rec.trial_outcome(rec.COST, -208499.95, 16.866)
    assert 'fills more' in rec.trial_outcome(rec.SERVICE, 20, 1)
    assert 'higher cost' in rec.trial_outcome(rec.BALANCED, -20, -1)
    assert 'improves' in rec.trial_outcome(rec.BALANCED, 0, 1)
    assert 'tie' in rec.trial_outcome(rec.BALANCED, 0, 0)
    for budget in [0., .01, .75, 1.25, 3.5]:
        for fixed in [None, 0., 5000.]:
            for lead in (1,2,3):
                before = (.15, .5, 0., lead, budget, None, None, fixed)
                for change in scenarios.options(before).values():
                    after = change.apply(before)
                    assert len([i for i in range(8) if before[i]!=after[i]])==1
                    assert after[3] in [1,2,3] and change.new>=0 and change.index in (2,3,4,7)
                    assert change.index != (4 if fixed is not None else 7)
                    assert change not in scenarios.options(before, after).values()
    limiter = rec.RequestLimit()
    for _ in range(6):
        limiter.reserve()
    expect_error(limiter.reserve)
    for t in engine.sim_weeks:
        week = engine.weeks[t]
        past = engine.wide.loc[engine.wide.index < week].tail(4)
        expected = (past.fillna(0).sum().to_numpy() / 4) @ engine.COST
        assert np.isclose(rec.weekly_reference(engine, week), expected)
    print('PASS: all 26 weekly references, cost and service priorities, ties, trade-offs, different rates and request limits.')


def test_app():
    st.cache_data.clear()
    def detail(css):
        return next(x.value for x in app.markdown if f'class="{css}"' in x.value)

    def button():
        assert not app.exception and not app.error, (app.exception, app.error)
        return next(x for x in app.button if x.key and x.key.startswith('analyze_'))

    def reply(decision, code='reduce_budget', **notes):
        payload = {**notes, 'scenario_id': code}
        if decision is not None:
            payload['decision'] = decision
        message = {'role': 'assistant', 'content': json.dumps(payload), 'reasoning_content': 'ignored'}
        response.read.return_value = json.dumps({'choices': [{'finish_reason': 'stop', 'message': message}]}).encode()

    with patch.object(rec, 'HTTPSConnection') as connection, patch.object(st, 'secrets', {}), \
            patch.dict(os.environ, {'DEEPSEEK_API_KEY': '', 'OPENAI_API_KEY': 'unused-test-key'}):
        client = connection.return_value
        response = client.getresponse.return_value
        response.status = 200
        app = AppTest.from_file('app.py', default_timeout=120).run()
        assert '153,797.43' in detail('budget-context') and '192,246.79' in detail('budget-context')
        button().click().run()
        assert any('rule-based' in c.value for c in app.caption)
        assert not client.request.called
        st.secrets['advisor'] = {'DEEPSEEK_API_KEY': 'offline-test'}
        assert 'Suggested Action' in detail('advice-body') and 'rule-based' in detail('advice-body')
        assert '2 of 25' in detail('advice-body') and '99.024%' in detail('advice-body')
        reply(None, risk='Watch the service risk when tightening the purchasing budget.',
              monitor='Reject if shortages exceed 585.', trade_off='Untrusted extra text.')
        button().click().run()
        assert 'Watch the service risk' in detail('advice-body')
        assert button().disabled and client.request.call_count == 1
        method, path, body, headers = client.request.call_args.args
        request = json.loads(body)
        assert '585' not in detail('advice-body') and 'Untrusted' not in detail('advice-body')
        assert '17,734.61' in detail('advice-body')
        connection.assert_called_once_with('api.deepseek.com', timeout=8)
        assert request['max_tokens']==384
        assert (method,path) == ('POST','/chat/completions')
        assert headers['Authorization']=='Bearer offline-test'
        assert request['model']=='deepseek-v4-pro' and 'reasoning_effort' not in request
        assert request['thinking']=={'type':'disabled'} and request['stream'] is False
        assert [m['role'] for m in request['messages']]==['system', 'user']
        assert request['response_format']=={'type':'json_object'} and 'offline-test' not in json.dumps(request)
        assert 'JSON' in request['messages'][0]['content'] and 'ignored' not in detail('advice-body')
        snapshot = request['messages'][1]['content']
        assert not any(s in snapshot for s in ['SKU','Product_Name','Recorded_Order_Units'])
        single = json.loads(snapshot)
        chosen = single['plans']['Poisson Regression']
        peer = single['comparison_model']['4-Week Average (baseline)']
        assert single['same_cost_rates'] and chosen['inputs'] == peer['inputs']
        assert chosen['full_period']['purchase_spend'] == 3928970.40
        assert peer['full_period']['purchase_spend'] == 3985018.87
        assert '2,522.19' in single['evidence'] and '238.09' in single['evidence'] and '2,284.11' in single['evidence']
        assert single['scenarios']['reduce_budget'].endswith('1.15×')
        assert chosen['budget_usage']==dict(at_cap=2,order_weeks=25)
        assert rec.local_notes(single)['scenario_id']=='reduce_budget'
        assert 'maximum service' in rec.decision_guidance(dict(single,objective='Maximize Demand Filled'))
        expect_error(rec.validate_notes, dict(scenario_id='reduce_budget',risk='Supplier delays explain the shortage.'), single)
        expect_error(rec.validate_notes, dict(scenario_id='reduce_budget',risk='Check cash usage.',other='Unsupported'), single)
        assert 'Reprice' in rec.decision_guidance(dict(single,same_cost_rates=False))
        for m in [chosen, peer]:
            f = m['full_period']
            assert abs(f['holding_cost'] + f['unfilled_unit_cost'] - f['operating_cost']) < .011
        for label in ['Business Impact', 'Trade-offs &amp; Risks', 'Suggested Action']:
            assert label in detail('advice-body')
        original_sim = app.session_state.applied_simulation
        next(b for b in app.button if b.key and b.key.startswith('try_')).click().run()
        assert not app.exception and not app.error
        assert app.session_state.applied_simulation['parameters'][4]==1.15
        assert app.slider(key='budget_multiplier_slider').value==1.15
        assert app.number_input(key='budget_multiplier').value==1.15
        assert client.request.call_count==1 and 'Scenario' in detail('trial-scroll')
        app.button(key='restore_trial').click().run()
        assert app.session_state.applied_simulation['result'].equals(original_sim['result'])
        assert 'trial' not in app.session_state and app.slider(key='budget_multiplier_slider').value==1.25
        assert chosen['selected_week']['budget'] == peer['selected_week']['budget']
        app.run()
        assert button().disabled and client.request.call_count == 1
        other = AppTest.from_file('app.py', default_timeout=120).run()
        next(b for b in other.button if b.key and b.key.startswith('analyze_')).click().run()
        assert not other.exception and client.request.call_count == 1
        assert any('Watch the service risk' in x.value for x in other.markdown)
        original = app.selectbox(key='plan_week').value
        earlier = engine.weeks[engine.sim_weeks[1]]
        app.selectbox(key='plan_week').set_value(earlier).run()
        assert not button().disabled and 'Apr 10' in detail('budget-context')
        assert f'{rec.weekly_reference(engine, earlier):,.2f}' in detail('budget-context')
        app.selectbox(key='plan_week').set_value(original).run()
        assert button().disabled
        app.radio[0].set_value(rec.BALANCED).run()
        assert not button().disabled
        app.radio[0].set_value(rec.COST).run()
        app.button(key='save_plan_a').click().run()
        app.slider(key='budget_multiplier_slider').set_value(.75).run()
        assert 'Draft' in detail('budget-context') and '115,348.07' in detail('budget-context')
        assert button().disabled and client.request.call_count==1
        app.button(key='apply_changes').click().run()
        app.session_state['decision_views'] = 'Compare plans A / B'
        app.run()
        assert 'Plan B' in detail('budget-context') and not button().disabled
        assert client.request.call_count==1
        reply(None, 'middle_budget', plan_a='Check whether the higher purchasing allowance is available.',
              plan_b='Watch for unfilled demand under the tighter cap.')
        button().click().run()
        assert 'Plan A has the lowest operating cost' in detail('advice-body') and 'tighter cap' in detail('advice-body')
        assert client.request.call_count==2
        context = json.loads(json.loads(client.request.call_args.args[2])['messages'][1]['content'])
        assert set(context['plans']) == {'Plan A','Plan B'}
        assert context['plans']['Plan B']['selected_week']['budget']==115348.07
        saved_a = app.session_state.plan_a
        prior_b = app.session_state.applied_simulation
        assert '1.00×' in detail('advice-body')
        next(b for b in app.button if b.key and b.key.startswith('try_')).click().run()
        assert not app.exception and app.session_state.applied_simulation['parameters'][4]==1.
        assert 'Previous B' in detail('trial-scroll') and client.request.call_count==2
        assert '208,499.95' in detail('trial-scroll') and '+16.866 pp' in detail('trial-scroll')
        assert saved_a['plans'].equals(app.session_state.plan_a['plans'])
        assert app.session_state.trial['before']['result'].equals(prior_b['result'])
        app.button(key='restore_trial').click().run()
        assert app.session_state.applied_simulation['parameters']==prior_b['parameters']
        assert button().disabled and client.request.call_count==2
        app.selectbox(key='compare_week').set_value(earlier).run()
        assert 'Apr 10' in detail('budget-context') and not button().disabled
        assert client.request.call_count==2
        response.status = 429
        button().click().run()
        assert any('usage limit' in c.value for c in app.caption) and 'tighter cap' not in detail('advice-body')
        assert 'rule-based' in detail('advice-body') and 'Suggested Action' in detail('advice-body')
        assert '25 of 25' in detail('advice-body') and '1.00×' in detail('advice-body')
        assert not button().disabled
        next(b for b in app.button if b.key and b.key.startswith('try_')).click().run()
        assert app.session_state.applied_simulation['parameters'][4] == 1 and client.request.call_count==3
        app.button(key='restore_trial').click().run()
        assert client.request.call_count==3
        assert not app.exception
        response.status = 200
        reply('Plan B', 'middle_budget', plan_a='Check holding costs.', plan_b='Check unmet orders.')
        expect_error(rec.generate, context, 'offline-test')
        reply('Plan A', 'middle_budget', plan_a='A guaranteed $50 saving.', plan_b='Check unmet orders.')
        expect_error(rec.generate, context, 'offline-test')
        reply('Plan A', 'unlisted', plan_a='Check holding costs.', plan_b='Check unmet orders.')
        expect_error(rec.generate, context, 'offline-test')
        for reason, content in [('stop', '  '), ('stop','{'), ('length','{}'), ('content_filter',None)]:
            response.read.return_value = json.dumps({'choices': [{'finish_reason': reason,
                'message': {'content': content}}]}).encode()
            expect_error(rec.generate, context, 'offline-test')
        for status in [401,402,403,404,503]:
            response.status = status
            expect_error(rec.generate, context, 'offline-test')
        client.request.side_effect = TimeoutError()
        expect_error(rec.generate, context, 'offline-test')
        button().click().run()
        assert 'rule-based' in detail('advice-body') and '1.00×' in detail('advice-body')
        assert any('timed out' in c.value for c in app.caption)
        assert not button().disabled
    print('PASS: cross-session reuse, budget usage, actionable fallback after timeout or rate limit, rejected supplier claims.')
    print('PASS: Cost decomposition, one-click simulation and restore for both views, saved A and prior B, DeepSeek V4 Pro offline API contract, click-only generation, per-session reuse, pending edits, week changes, both views, missing key, timeout and rejected outputs.')


def test_trial_controls():
    # Isolate this flow from the preceding simulated timeout and rate-limit calls.
    st.cache_resource.clear()
    st.cache_data.clear()
    def suggest(brief, key):
        return rec.validate_notes(dict(decision=brief['decision'], scenario_id=code,
                                       risk='Watch for rising unfilled demand.',
                                       monitor='Compare the holding and unfilled-unit costs.'), brief)

    def click(prefix):
        next(b for b in app.button if b.key and b.key.startswith(prefix)).click().run()
        assert not app.exception

    with patch.object(rec, 'HTTPSConnection', side_effect=AssertionError('Unexpected network call')), \
            patch.dict(os.environ, {'DEEPSEEK_API_KEY': 'offline-test'}), \
            patch.object(rec, 'generate', side_effect=suggest) as mocked:
        app = AppTest.from_file('app.py', default_timeout=120).run()
        code = 'longer_lead'
        default_week = app.session_state.plan_week
        click('analyze_')
        with patch.object(scenarios.Change, 'apply', side_effect=ValueError('stale inputs')):
            click('try_')
            assert app.error and 'trial' not in app.session_state
            assert app.session_state.applied_simulation['parameters'][3] == 1
        click('try_')
        assert app.selectbox(key='lead_time_weekly').value == 2 and app.session_state.plan_week < default_week
        click('restore_trial')
        assert app.selectbox(key='lead_time_weekly').value == 1 and app.session_state.plan_week == default_week
        app.session_state['budget_unit_tabs'] = '$/Week'
        app.run()
        click('apply_changes')
        code = 'raise_budget'
        click('analyze_')
        click('try_')
        assert app.number_input(key='budget_fixed').value == 11000 and len(app.slider) == 0
        click('keep_trial')
        assert 'trial' not in app.session_state and app.session_state.applied_simulation['parameters'][7] == 11000
        code = 'raise_stock'
        click('analyze_')
        click('try_')
        assert app.number_input(key='current_inventory').value == 1.25
        app.number_input(key='current_inventory').set_value(1.50).run()
        assert app.button(key='restore_trial').disabled and app.button(key='keep_trial').disabled
        click('apply_changes')
        assert 'trial' not in app.session_state and app.session_state.applied_simulation['parameters'][2] == 1.50
        assert mocked.call_count == 3
    print('PASS: failure before applying, lead and week restoration, fixed budget, keep, stock and pending edits.')


if __name__ == '__main__':
    test_rules()
    test_app()
    test_trial_controls()
