from backend.storage import memory_store as store

def test_memory_roundtrip_and_muted_trigger(tmp_path,monkeypatch):
    monkeypatch.setattr(store,'PATH',tmp_path/'memory.json')
    memory=store.default_memory();memory.muted_trigger_types=['season'];memory.dislikes.append('测试雷区')
    store.write_memory(memory)
    assert store.read_memory()==memory
    assert list(tmp_path.iterdir())==[tmp_path/'memory.json']

def test_gift_budget_does_not_override_self_budget(monkeypatch,tmp_path):
    import asyncio
    from backend.engine import agent_pipeline as pipeline
    from backend.schemas import ChatRequest
    from backend.main import CATALOG
    monkeypatch.setattr(store,'SESSION_PATH',tmp_path/'session.json')
    calls=[];writes=[]
    async def fake(*args,**kwargs):
        calls.append(1)
        return ({'intent':'gift_consult','detected_budget_max':600} if len(calls)==1 else {'reply_markdown':'测试礼赠解释'}, {'prompt_tokens':1,'completion_tokens':1,'total_tokens':2})
    monkeypatch.setattr(pipeline,'call_json',fake);monkeypatch.setattr(pipeline,'write_memory',lambda m:writes.append(m))
    response=asyncio.run(pipeline.run_turn(ChatRequest(message='送妈妈预算600',mode='gift:mom'),store.default_memory(),CATALOG,{}))
    assert writes[0].budget_ceiling==350
    assert response.strategy_telemetry.inferred_signals['budget_ceiling']==600
