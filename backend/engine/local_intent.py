"""Honest fallback parser: deterministic rules, never represented as model reasoning."""
import re
from backend.schemas import Intent

def parse_local(message,mode,catalog,session):
    domain='fragrance' if any(w in message for w in ['香水','香氛','晕香','大地','谭道','茶香']) else 'makeup' if any(w in message for w in ['粉底','底妆','唇釉','口红','色号','眼影','彩妆','搓泥']) else 'skincare'
    category=None
    for words,cat in [(['粉底','气垫','底妆'],'base_makeup'),(['口红','唇釉','唇泥'],'lip'),(['眼影','腮红'],'eye_cheek'),(['精华','A醇','视黄醇','猛药'],'essence'),(['面霜','乳液','宝瓶','弹簧霜'],'cream'),(['神仙水','菌菇水','洁面','调理水'],'cleanser_toner'),(['防晒','眼霜','面膜'],'sunscreen_eye_mask')]:
        if any(w in message for w in words):category=cat;break
    ids=[p.id for p in catalog if p.name in message or any(a.lower() in message.lower() for a in p.aliases if a)]
    if ids:
        matched=next((p for p in catalog if p.id in ids and p.category==category),next(p for p in catalog if p.id==ids[0]))
        category=category or matched.category;domain=matched.domain
    budget=re.search(r'(?:预算|最多|不超过|上限|控制在)[^\d]{0,5}(\d{1,5})',message) or re.search(r'(\d{1,5})\s*(?:元|块)?\s*(?:左右|以内|预算|配齐|配一套|整套)',message)
    budget_val=int(budget.group(1) or budget.group(2)) if budget else None
    tier='L4' if any(w in message for w in ['贵妇','月光宝瓶','不在乎赠品','原价买','专柜护理']) else 'L3' if any(w in message for w in ['同量中样','买一送一','克单价','官旗套组']) and '直播' not in message else None
    if tier is None and budget_val is not None:
        tier='L1' if budget_val<150 else 'L2' if budget_val<500 else 'L3' if budget_val<=1500 else 'L4'
    attitude='high' if any(w in message for w in ['新锐也可以','新锐','不介意国货']) else 'low' if any(w in message for w in ['只想大牌','只要大牌','求稳']) else None
    requested=[]
    for word,slot in [('洁面','cleanser'),('精华','essence'),('面霜','cream'),('乳液','cream'),('防晒','sunscreen'),('底妆','base_makeup'),('粉底','base_makeup'),('口红','lip'),('保湿水','toner'),('爽肤水','toner')]:
        if word in message and slot not in requested:requested.append(slot)
    if '水乳' in message:
        for slot in ['toner','cream']:
            if slot not in requested:requested.append(slot)
    bundle=bool(budget_val is not None and len(requested)>=2 and any(w in message for w in ['配齐','整套','搭配','配一套','一次配']))
    feedback='反馈' in message or '收货' in message
    feedback_id=re.search(r'SKU[:：]\s*([\w-]+)',message)
    negative=any(w in message for w in ['闷痘','搓泥','刺痛','不舒服','晕香'])

    # Dynamic memory evolution signal extraction (short-term episode vs baseline drift vs recovery)
    mem_sig='none';ep_cause=None;ep_ttl=None;skin_shift=None;temp_avoid=[];confirm_dim=None
    has_recovery=any(w in message for w in ['不敏感了','恢复稳定','已恢复稳定','恢复了','耐受恢复','解锁功效','可以用功效','重新用酸'])
    has_perm_cue=any(w in message for w in ['变成干皮','转干皮','转混干','一直干','长期偏干','年龄增长','年纪大了','半年都干','搬到北方','以后都要滋润','确认转'])
    has_temp_cause=any(w in message for w in ['医美','光子','热玛吉','水光','激光','换季','这段时间','这几天','最近','暂时','先别用','不能用高功效','敏感期','停酸'])
    has_temp_symptom=any(w in message for w in ['干','敏','泛红','爆皮','刺痛','屏障','高功效','猛药','酸','A醇','视黄醇','温和','滋润'])
    if has_recovery:
        mem_sig='recovery_confirmed'
    elif has_perm_cue and not any(w in message for w in ['医美','光子','水光','最近换季','这几天']):
        mem_sig='baseline_shift'
        skin_shift='干皮/混干轻敏肌' if any(w in message for w in ['干皮','一直干','偏干','滋润']) else '混干轻敏肌'
        if any(w in message for w in ['以后都要','一直是','彻底变','长期变','搬到北方','确认转']):
            confirm_dim='skin_type'
    elif has_temp_cause and has_temp_symptom:
        mem_sig='temporary_episode'
        ep_cause=next((w for w in ['医美','光子嫩肤','光子','热玛吉','水光','换季','敏感期','停酸'] if w in message),'近期屏障敏感波动')
        ep_ttl=21 if any(w in message for w in ['医美','光子','热玛吉','水光']) else (30 if '换季' in message else 14)
        skin_shift='临时偏干敏（屏障修护期）' if ('干' in message or '敏' in message or '医美' in message) else None
        if any(w in message for w in ['高功效','猛药','酸','A醇','视黄醇','敏感','医美','屏障']):
            temp_avoid=['水杨酸','果酸','强剥脱酸','视黄醇','A醇','高浓度VC']

    return Intent(intent='budget_bundle_plan' if bundle else 'post_purchase_feedback' if feedback else 'membership_benefit' if '会员' in message else 'gift_consult' if mode!='self' else 'evaluate_seeding' if ids else 'find_recommendation',target_domain=domain,mentioned_product_ids=ids[:2],raw_product_keywords=[message[:160]],needed_category=category,requested_slots=requested if bundle else [],detected_budget_max=budget_val,detected_price_tier=tier,detected_white_label_attitude=attitude,feedback_sku_id=feedback_id[1] if feedback_id else None,feedback_sentiment=('negative' if negative else 'positive') if feedback else None,stop_feed_requested=any(w in message for w in ['不要再推','不买了','已经买了','别推荐']),memory_signal_type=mem_sig,episode_cause=ep_cause,episode_ttl_days=ep_ttl,observed_skin_shift=skin_shift,temp_avoid_actives=temp_avoid,confirm_drift_dimension=confirm_dim)
