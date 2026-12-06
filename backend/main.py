import asyncio
import json
from pathlib import Path
from fastapi import FastAPI,HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from backend.config import ROOT,llm_config
from backend.schemas import ProductSKU,UserMemory,ChatRequest,LLMConfig
from backend.storage.memory_store import read_memory,write_memory,default_memory,read_session,write_session,reset_sessions
from backend.engine.agent_pipeline import run_turn
from backend.llm.client import LLMFailure,AuthenticationFailure,call_json
app=FastAPI(title='Personal Beauty & Gift Agent')
app.add_middleware(CORSMiddleware,allow_origins=['http://localhost:5173','http://127.0.0.1:5173'],allow_methods=['GET','POST','PUT'],allow_headers=['Content-Type'])
CATALOG=[ProductSKU.model_validate(p) for p in json.loads((ROOT/'backend/data/catalog.json').read_text())]
SCENARIOS=json.loads((ROOT/'backend/data/scenarios.json').read_text())
lock=asyncio.Lock()
@app.get('/api/state')
def state(): return {'memory':read_memory(),'feed_signals':{'stop_feed_signal':read_session('feed').stop_feed_signal,'reason':read_session('feed').session_summary},'catalog':CATALOG,'scenarios':SCENARIOS,'llm_defaults':{k:v for k,v in llm_config().items() if k!='api_key'},'llm_configured':bool(llm_config()['api_key']),'data_notice':'1,500款策略沙盘档案；真实名称锚点之外的配方、价格、评价、退货及权益均为合成样本，非真实平台测评。'}
@app.put('/api/memory')
async def save_memory(memory:UserMemory):
    async with lock:
        before=read_memory()
        added={v.sku_id for v in memory.vanity_items}-{v.sku_id for v in before.vanity_items}
        if added:
            feed=read_session('feed');feed.stop_feed_signal=True;feed.session_summary='商品已加入梳妆台，停止同类重复推荐';write_session(feed)
        return write_memory(memory)
@app.post('/api/memory/reset')
async def reset_memory():
    async with lock:
        reset_sessions()
        return write_memory(default_memory())
class MuteRequest(BaseModel):
    trigger_type:str = Field(max_length=50)
@app.post('/api/triggers/mute')
async def mute(req:MuteRequest):
    async with lock:
        m=read_memory()
        if req.trigger_type not in m.muted_trigger_types:m.muted_trigger_types.append(req.trigger_type)
        return write_memory(m)
@app.post('/api/settings/test')
async def test_settings(config:LLMConfig):
    try:
        _,usage=await call_json(llm_config(config),'回复JSON {"ok":true}',{})
        return {'ok':True,'token_usage':usage}
    except LLMFailure as e: raise HTTPException(400,str(e))
@app.post('/api/chat')
async def chat(req:ChatRequest):
    config=llm_config(req.config)
    if not config['api_key'] or config['api_key']=='your_api_key_here': raise HTTPException(400,'请配置有效 API Key')
    try:
        async with lock: return await run_turn(req,read_memory(),CATALOG,config)
    except AuthenticationFailure as e: raise HTTPException(400,str(e))
    except LLMFailure as e: raise HTTPException(502,str(e))
class FeedEvent(BaseModel):
    action: str = Field(pattern=r'^(purchased|declined)$')
@app.post('/api/feed/event')
async def feed_event(event:FeedEvent):
    async with lock:
        feed=read_session('feed');feed.stop_feed_signal=True
        feed.session_summary='用户已购，停止同类重复推荐' if event.action=='purchased' else '用户拒绝本轮推荐，停止同类重复推荐'
        write_session(feed)
        return {'stop_feed_signal':True,'reason':feed.session_summary}
if (ROOT/'frontend/dist').exists(): app.mount('/',StaticFiles(directory=ROOT/'frontend/dist',html=True),name='frontend')
