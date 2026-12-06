import json
import os
import tempfile
from pathlib import Path
from datetime import date
from backend.schemas import UserMemory,SessionState
PATH=Path(os.getenv('MEMORY_PATH',str(Path(__file__).resolve().parents[1]/'data/user_memory.json')))
SESSION_PATH=Path(os.getenv('SESSION_PATH',str(PATH.with_name('session_state.json'))))

def atomic_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.memory-')
    try:
        with os.fdopen(fd,'w') as f:json.dump(data,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def default_gift_vanities(today=None):
    today=today or date.today().isoformat()
    mk=lambda rows:[dict(sku_id=id,name=name,domain=domain,slot=slot,routine_time=time,key_actives=actives,added_at=today) for id,name,domain,slot,time,actives in rows]
    return {
        'mom':mk([
            ('hero02','海蓝之谜 精萃水','skincare','toner','AM_PM',['保湿成分']),
            ('hero08','雅诗兰黛 小棕瓶','skincare','essence','PM',['保湿成分']),
            ('pair1b','适乐肤 CeraVe修护保湿霜','skincare','cream','AM_PM',['神经酰胺','泛醇']),
            ('gift04','欧舒丹 乳木果护手香氛礼盒','skincare','hand_cream','AM',['甘油']),
        ]),
        'bestie':mk([
            ('hero03','悦木之源 菌菇水','skincare','toner','AM_PM',['保湿成分']),
            ('hero14','雅诗兰黛 DW粉底液','makeup','base_makeup','AM',['成膜剂']),
            ('hero17','MAC 子弹头Chili','makeup','lip','AM',['雾面丝绒']),
            ('hero23','蒂普提克 谭道','fragrance','perfume','AM',['雪松','檀木']),
        ]),
    }

def default_memory():
    today=date.today().isoformat()
    items=[('base03','宝拉珍选 2%水杨酸调理水','skincare','toner','PM',['水杨酸']),('base05','理肤泉 B5积雪草舒缓乳','skincare','cream','AM_PM',['积雪草','泛醇']),('base07','安热沙 小金瓶轻薄防晒乳','skincare','sunscreen','AM',['防晒剂','高硅成膜剂']),('tea01','雅顿 白茶淡香水','fragrance','perfume','AM',['淡茶香'])]
    gv=default_gift_vanities(today)
    return UserMemory(skin_type='混油轻敏肌（T区出油、换季两颊易泛红，肤色自然黄一白）',concerns=['闭口控油','换季维稳','防搓泥底妆'],likes=['神经酰胺','泛醇','木质茶香','低饱和豆沙色'],dislikes=['高浓度酒精','浓白花香精','荧光粉调','厚重黏腻'],price_sensitivity_tier='L2',budget_ceiling=350,white_label_tolerance='medium',favorite_brands=['娇韵诗','珀莱雅'],vanity_items=[dict(sku_id=id,name=name,domain=domain,slot=slot,routine_time=time,key_actives=actives,added_at=today) for id,name,domain,slot,time,actives in items],gift_profiles=[dict(id='mom',label='妈妈（48岁）',age_group='45+',skin_or_style='干敏肌、温和抗老',brand_expectation='知名品牌，官方礼盒与手提袋',likes=['温和抗老','玻色因','神经酰胺','高保湿修护'],taboos=['浓香精','强剥脱酸'],past_gifts=[],budget_range='400–650',vanity_items=gv['mom']),dict(id='bestie',label='闺蜜小琳（24岁）',age_group='20–30',skin_or_style='混油皮，喜欢木质香',brand_expectation='设计简洁，有心意',likes=['木质茶香','控油持妆','低饱和豆沙'],taboos=['浓甜香'],past_gifts=[],budget_range='200–400',vanity_items=gv['bestie'])],muted_trigger_types=[])

def read_memory():
    if not PATH.exists():return default_memory()
    data=json.loads(PATH.read_text())
    changed=False
    # Additive migration: preserve prior purchases, preferences and budgets.
    if 'price_sensitivity_tier' not in data:
        backup=PATH.with_name('user_memory.v1.backup.json')
        if not backup.exists():atomic_json(backup,data)
        data['price_sensitivity_tier']='L2'
        data['favorite_brands']=['娇韵诗','珀莱雅']
        for item in data.get('vanity_items',[]):
            item.setdefault('domain','skincare')
            if item.get('sku_id')=='base07' and '高硅成膜剂' not in item['key_actives']:item['key_actives'].append('高硅成膜剂')
        changed=True
    gv=default_gift_vanities()
    default_likes={'mom':['温和抗老','玻色因','神经酰胺','高保湿修护'],'bestie':['木质茶香','控油持妆','低饱和豆沙']}
    for gp in data.get('gift_profiles',[]):
        gid=gp.get('id')
        if gid in gv and not gp.get('vanity_items'):gp['vanity_items']=gv[gid];changed=True
        if gid in default_likes and not gp.get('likes'):gp['likes']=default_likes[gid];changed=True
    if changed:atomic_json(PATH,data)
    return UserMemory.model_validate(data)

def write_memory(memory):atomic_json(PATH,memory.model_dump());return memory

def read_session(session_id='default'):
    sessions=json.loads(SESSION_PATH.read_text()) if SESSION_PATH.exists() else {}
    return SessionState.model_validate(sessions.get(session_id,{'session_id':session_id}))

def write_session(session):
    sessions=json.loads(SESSION_PATH.read_text()) if SESSION_PATH.exists() else {}
    sessions[session.session_id]=session.model_dump()
    # Bound local storage in a single-user demo with many browser sessions.
    if len(sessions)>100:sessions=dict(list(sessions.items())[-100:])
    atomic_json(SESSION_PATH,sessions);return session

def reset_sessions():atomic_json(SESSION_PATH,{})

def remember_turn(session,message,reply,intent,candidate_ids,mode):
    compressed=len(session.recent_turns)>=6
    if compressed:
        session.session_summary=(intent.session_summary or f'规则状态摘要：场景{mode}；需求{intent.needed_category or intent.target_domain}；最近候选{",".join(session.last_candidate_ids[:3])}；按长期记忆避开黑榜')[:700]
    session.recent_turns=(session.recent_turns+[{'role':'user','content':message},{'role':'assistant','content':reply}])[-6:]
    session.last_candidate_ids=candidate_ids;session.mode=mode
    write_session(session)
    return compressed
