from backend.schemas import IngredientCheckResult
from backend.engine.memory_evolution import resolve_effective_profile

def has(values,tags):return any(t in v for v in values for t in tags)
def check_product(product,memory,target='self'):
    profile=next((p for p in memory.gift_profiles if p.id==target),None)
    resolved=resolve_effective_profile(memory) if not profile else None
    skin=profile.skin_or_style if profile else resolved['effective_skin']
    dislikes=profile.taboos if profile else resolved['effective_dislikes']
    own=[] if profile else [v for v in memory.vanity_items if v.status!='paused' and v.sku_id!=product.id]
    domain={'skincare':'skincare_ingredient','makeup':'makeup_pilling_tone','fragrance':'fragrance_migraine'}[product.domain]
    result=[]
    def add(level,reason,other=None,advice='先简化护理，避免同时叠加刺激成分',check_domain=domain):
        result.append(IngredientCheckResult(target_name=product.name,conflict_with=other,check_domain=check_domain,level=level,reason=reason,action_advice=advice))
    if profile and any(v.name==product.name or (v.sku_id and v.sku_id==product.id) for v in profile.vanity_items):
        add('YELLOW','她自己的梳妆台已经有这款在用了，送礼换个搭配款或礼盒更有新鲜感',product.name,'可优先选同系列未入手的互补单品或官方礼盒')
    searchable=product.irritants+product.key_actives+[product.name]+product.real_negative_tags
    if product.fragrance_profile:searchable+=[product.fragrance_profile.get('notes',''),*product.fragrance_profile.get('migraine_tags',[])]
    if product.makeup_profile:searchable+=product.makeup_profile.get('tone_fit',[])
    for taboo in dislikes:
        if taboo and any(x and (taboo in x or x in taboo) for x in searchable):add('RED',f'命中个人黑榜：{taboo}',advice='换成未命中雷区的候选，不通过减量来绕过禁忌',check_domain='safety_veto')
    if any(tag in skin for tag in product.skin_avoid):add('RED','档案标记了不适合当前肤质的使用边界',advice='选适合当前肤质的替代档案')
    if product.domain=='skincare':
        if ('敏' in skin or '干' in skin) and has(product.irritants,['强剥脱酸','强皂基']):add('RED','刺激性与当前肤质不匹配')
        if 'Pitera' in product.key_actives and ('干' in skin or '敏' in skin):add('YELLOW','发酵类活性对干敏肌的耐受差异较大',advice='先核实完整配方，小范围试用；不适时不要继续叠加')
        acid=['水杨酸','果酸','复合酸','强剥脱酸'];ret=['视黄醇','A醇']
        for item in [i for i in own if i.domain=='skincare']:
            a,b=product.key_actives,item.key_actives
            if (has(a,acid) and has(b,ret)) or (has(b,acid) and has(a,ret)):add('RED' if '敏' in skin else 'YELLOW','酸类与视黄醇叠加增加刺激风险',item.name,'轻敏肌暂不引入；耐受肌分开晚间、低频建立耐受')
            if has(a,acid) and has(b,acid):add('RED','多重酸类重复剥脱风险',item.name)
            if (has(a,['高浓度VC','原型VC']) and has(b,acid+['10%烟酰胺'])) or (has(b,['高浓度VC','原型VC']) and has(a,acid+['10%烟酰胺'])):add('YELLOW','高浓度活性叠加需考虑耐受，建议错开',item.name,'VC放早间，其余活性不同晚间使用')
    elif product.domain=='makeup' and product.makeup_profile:
        mp=product.makeup_profile
        if product.slot=='base_makeup' and mp.get('pilling_risk_with_silicone'):
            for item in own:
                if has(item.key_actives,['高硅成膜剂']) or ('厚重' in item.name and item.slot=='cream'):add('YELLOW','与现有成膜防晒或厚重面霜叠加，存在搓泥风险',item.name,'先让防晒成膜，再少量按压底妆；局部测试，不揉搓')
        if ('黄' in skin or '橄榄' in skin) and has(mp.get('tone_fit',[]),['荧光','芭比粉']):add('RED','色调与黄/橄榄肤色的已知偏好冲突',advice='换低饱和豆沙或适合黄调的色号，先试色')
        if '干' in skin and mp.get('finish')=='哑光':add('YELLOW','强哑光底妆在干皮上可能显纹卡粉',advice='先做保湿打底并局部薄涂，避免反复厚叠')
    elif product.domain=='fragrance' and product.fragrance_profile:
        tags=product.fragrance_profile.get('migraine_tags',[])
        for taboo in dislikes:
            if has(tags,[taboo]) or any(t in taboo for t in tags):add('RED','香调命中个人晕香雷区',advice='优先试香，不用低剂量绕过已知晕香偏好')
        if target=='mom' and has(tags,['浓甜','化工奶甜','浓白花']):add('RED','浓甜或浓白花风格不适合当前长辈礼赠档案',advice='选低试错试香礼盒，先确认对方接受的香调')
    return result or [IngredientCheckResult(target_name=product.name,check_domain=domain,level='GREEN',reason='当前成分配伍未发现已知冲突，具体仍因个人肤质而异',action_advice='先做局部试用或试香，再决定是否引入')]

def routine(memory,checks):
    blocked={c.conflict_with for c in checks if c.level in ['RED','YELLOW'] and c.conflict_with}
    active=[i for i in memory.vanity_items if i.domain=='skincare' and i.status!='paused' and i.name not in blocked]
    if any(c.level=='RED' and c.check_domain=='skincare_ingredient' for c in checks):active=[i for i in active if not has(i.key_actives,['水杨酸','果酸','视黄醇','A醇'])]
    slots=['cleanser','toner','essence','eye_cream','cream','sunscreen','mask'];active.sort(key=lambda i:slots.index(i.slot) if i.slot in slots else 99)
    return [{'time':label,'steps':[i.name for i in active if i.routine_time in [time,'AM_PM']]} for time,label in [('AM','早间'),('PM','晚间')]]


def check_described_combination(message,memory,target='self'):
    """Check explicitly described actives without pretending to identify an unknown SKU."""
    profile=next((p for p in memory.gift_profiles if p.id==target),None)
    skin=profile.skin_or_style if profile else resolve_effective_profile(memory)['effective_skin']
    if has([message],['水杨酸','果酸','复合酸']) and has([message],['视黄醇','A醇','a醇']):
        return [IngredientCheckResult(target_name='你描述的酸类与A醇组合（未核实具体配方）',check_domain='skincare_ingredient',level='RED' if '敏' in skin else 'YELLOW',reason='文字中同时出现酸类和A醇；不能据此认定两款可同时厚涂',action_advice='不要把这段描述当作配伍许可；先简化护理并补充完整产品配方')]
    return []
