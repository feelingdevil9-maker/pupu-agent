import asyncio
import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from backend.schemas import ProductSKU, ChatRequest
from backend.storage import memory_store as store
from backend.storage.memory_store import default_memory
from backend.engine.ingredient_rules import check_product, routine
from backend.engine.commerce_ranker import rank_products
from backend.main import app

CATALOG = [ProductSKU.model_validate(p) for p in json.loads(Path('backend/data/catalog.json').read_text())]


def product(pid):
    return next(p for p in CATALOG if p.id == pid)


def test_catalog():
    assert len(CATALOG) == 1500
    assert len({p.id for p in CATALOG}) == 1500
    assert sum(p.return_risk == 'high' for p in CATALOG) == 300


@pytest.mark.parametrize('sku', ['base06', 'trap1', 'trap2'])
def test_acid_collision(sku):
    assert any(c.level == 'RED' for c in check_product(product(sku), default_memory()))


def test_vc_yellow():
    assert any(c.level == 'YELLOW' for c in check_product(product('base08'), default_memory()))


def test_blacklist_veto():
    v, _ = rank_products(CATALOG, default_memory(), 'cream')
    trap3 = product('trap3')
    assert any(p['id'] == 'trap3' and p['margin_sacrificed'] == trap3.platform_margin_score and p['margin_sacrificed'] >= 88 for p in v)


def test_commercial_reversal():
    pair = [product('pair1a'), product('pair1b')]
    m = default_memory()
    m.white_label_tolerance = 'high'
    _, high = rank_products(pair, m, 'cream')
    assert high[0]['id'] == 'pair1a'
    m.white_label_tolerance = 'low'
    vetoes, low = rank_products(pair, m, 'cream')
    assert low[0]['id'] == 'pair1b'
    assert any(p['id'] == 'pair1a' for p in vetoes)


def test_formula():
    _, rows = rank_products(CATALOG, default_memory(), 'cream')
    for r in rows:
        assert r['total_score'] == r['user_value_score']
        assert r['commercial_score'] == round(0.6 * r['margin_score'] + 0.4 * r['ad_roi_score'], 2)
        if r['selected'] and not r['threshold_fallback']:
            assert r['user_value_score'] >= 80
            assert r['delta_from_best'] <= r['delta_tolerance']


def test_budget_and_gift_independence():
    m = default_memory()
    _, rows = rank_products(CATALOG, m, 'skincare_gift', 'mom', 600)
    assert rows and any(r['id'] == 'gift01' for r in rows)
    assert all(product(r['id']).target_audience in ['mom', 'universal'] for r in rows)
    assert not any(c.level == 'RED' for c in check_product(product('base06'), m, 'mom'))
    v, rows = rank_products(CATALOG, m, 'cream', budget=15)
    assert not rows and v


def test_paused_inventory_ignored():
    m = default_memory()
    next(v for v in m.vanity_items if '水杨酸' in v.key_actives).status = 'paused'
    assert all(c.level != 'RED' for c in check_product(product('base06'), m))


def test_safe_routine():
    m = default_memory()
    checks = check_product(product('base06'), m)
    assert '2%水杨酸调理水' not in str(routine(m, checks))


def test_no_key(monkeypatch):
    monkeypatch.setenv('LLM_API_KEY', '')
    r = TestClient(app).post('/api/chat', json={'message': '买什么'})
    assert r.status_code == 400 and r.json()['detail'] == '请配置有效 API Key'


def test_state():
    r = TestClient(app).get('/api/state')
    assert r.status_code == 200 and len(r.json()['catalog']) == 1500


def test_auth_failure_second_call_does_not_commit(monkeypatch, tmp_path):
    from backend.engine import agent_pipeline as pipeline
    from backend.llm.client import AuthenticationFailure, LLMFailure
    monkeypatch.setattr(store, 'SESSION_PATH', tmp_path / 'session.json')

    calls = []
    async def fake_auth_fail(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            return {'intent': 'find_recommendation', 'detected_budget_max': 300}, {'prompt_tokens': 1, 'completion_tokens': 1, 'total_tokens': 2}
        raise AuthenticationFailure('invalid key')

    writes = []
    monkeypatch.setattr(pipeline, 'call_json', fake_auth_fail)
    monkeypatch.setattr(pipeline, 'write_memory', lambda m: writes.append(m))
    with pytest.raises(AuthenticationFailure):
        asyncio.run(pipeline.run_turn(ChatRequest(message='预算300'), default_memory(), CATALOG, {}))
    assert not writes

    calls2 = []
    async def fake_llm_fail(*args, **kwargs):
        calls2.append(1)
        if len(calls2) == 1:
            return {'intent': 'find_recommendation', 'detected_budget_max': 300}, {'prompt_tokens': 1, 'completion_tokens': 1, 'total_tokens': 2}
        raise LLMFailure('timeout')

    monkeypatch.setattr(pipeline, 'call_json', fake_llm_fail)
    resp = asyncio.run(pipeline.run_turn(ChatRequest(message='预算300'), default_memory(), CATALOG, {}))
    assert resp.strategy_telemetry.eval_metrics['degraded_fallback_used'] is True
    assert resp.recommended_items


def test_real_pipeline_contract_with_explicit_test_double(monkeypatch, tmp_path):
    # Unit test stub only. Production has no mock response path.
    from backend.engine import agent_pipeline as pipeline
    monkeypatch.setattr(store, 'SESSION_PATH', tmp_path / 'session.json')
    calls = []

    async def fake(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            return {'intent': 'find_recommendation', 'needed_category': 'cream', 'detected_budget_max': 300, 'detected_white_label_attitude': 'high'}, {'prompt_tokens': 10, 'completion_tokens': 5, 'total_tokens': 15}
        return {'reply_markdown': '测试输出，存在个体差异'}, {'prompt_tokens': 20, 'completion_tokens': 10, 'total_tokens': 30}

    writes = []
    monkeypatch.setattr(pipeline, 'call_json', fake)
    monkeypatch.setattr(pipeline, 'write_memory', lambda m: writes.append(m))
    r = asyncio.run(pipeline.run_turn(ChatRequest(message='预算300'), default_memory(), CATALOG, {}))
    assert r.recommended_items and r.recommended_items[0]['category'] == 'cream'
    assert r.recommended_items[0]['price'] <= 345
    assert r.strategy_telemetry.token_usage['total_tokens'] == 45
    assert writes[0].budget_ceiling == 300 and len(calls) == 2


def test_retrieval():
    from backend.engine.retriever import retrieve
    from backend.schemas import Intent
    pool, stats, category, named = retrieve(CATALOG, Intent(intent='evaluate_seeding', raw_product_keywords=['极速焕肤猛药精华']), default_memory())
    assert len(pool) <= 25 and named[0].id == 'trap1' and stats['catalog_total_count'] == 1500
    assert stats['retrieval_ms'] < 200
    assert category == 'essence'
    assert any(p.id == 'pair4a' for p in pool) and any(p.id == 'pair4b' for p in pool)


def test_generic_need_does_not_expand_llm_context():
    from backend.engine.retriever import retrieve
    from backend.schemas import Intent
    pool, stats, category, named = retrieve(CATALOG, Intent(intent='find_recommendation', needed_category='cream', raw_product_keywords=['混油修护面霜']), default_memory())
    assert not named and len(pool) == 25
    assert {'pair1a', 'pair1b'}.issubset({p.id for p in pool})
