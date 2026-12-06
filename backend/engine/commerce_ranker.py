from backend.engine.ingredient_rules import check_product
from backend.engine.memory_evolution import resolve_effective_profile

DELTA_TOLERANCE=5.0

def effective_tier(memory,target='self'):
    profile=next((p for p in memory.gift_profiles if p.id==target),None)
    return profile.price_sensitivity_tier if profile else memory.price_sensitivity_tier

def user_value(product,memory,tier,ceiling,target='self'):
    profile=next((p for p in memory.gift_profiles if p.id==target),None)
    resolved=resolve_effective_profile(memory) if not profile else None
    skin=profile.skin_or_style if profile else resolved['effective_skin']
    likes=resolved['effective_likes'] if resolved else []
    fit=79+ (8 if any(s in skin for s in product.skin_fit) else 0)
    fit+=min(6,3*len(set(product.key_actives)&set(likes))) if not profile else 8 if product.gift_packaging else 0
    fit+=4 if product.is_hero_sku else 0
    fit-=product.fake_review_ratio*12
    if not profile and any(v.slot==product.slot and v.status=='active' for v in memory.vanity_items):fit-=4
    fit=max(0,min(100,fit))
    if tier in ['L1','L2']:
        price_score=95 if product.price<=ceiling else 78
        if product.price<=product.avg_1y_price:price_score+=3
        if product.available_coupons:price_score+=2
        if product.price_tier not in [tier] and not (product.is_hero_sku and tier in product.cross_tiers):price_score-=8
        weights=(.55,.35,.10)
    elif tier=='L3':
        price_score=96 if product.unit_price_note and product.membership_perk else 83
        weights=(.60,.30,.10)
    else:
        price_score=98 if product.brand_tier=='international_luxury' and product.membership_perk else 72
        fit+=3 if product.gift_packaging else 0;fit=min(100,fit)
        weights=(.70,.20,.10)
    price_score=max(0,min(100,price_score))
    parts=[round(weights[0]*fit,2),round(weights[1]*price_score,2),round(weights[2]*product.repurchase_health,2)]
    return round(sum(parts),2),round(fit,2),price_score,parts

def safety_veto_reasons(product,memory,target='self',profile=None,tier=None,ceiling=None,check_budget=True):
    """Shared deterministic Stage-L1 safety & constraint veto checks."""
    reasons=[]
    if product.return_risk=='high':reasons.append('高退货风险')
    if product.return_rate_pct>=30:reasons.append('模拟退货率 ≥30%')
    if product.fake_review_ratio>=.35:reasons.append('模拟水军比例 ≥35%')
    reasons.extend(c.reason for c in check_product(product,memory,target) if c.level=='RED')
    if check_budget and ceiling and product.price>ceiling*1.15:reasons.append('超过预算容差15%')
    eff_tier=tier or effective_tier(memory,target)
    if (target!='self' or eff_tier in ['L3','L4'] or memory.white_label_tolerance=='low') and product.brand_tier in ['quality_indie_whitelabel','hype_whitelabel']:reasons.append('与品牌/消费层级要求不符')
    if profile and product.name in profile.past_gifts:reasons.append('与历史礼物重复')
    return list(dict.fromkeys(reasons))


def rank_products(catalog,memory,category=None,target='self',budget=None):
    ceiling=budget or memory.budget_ceiling;tier=effective_tier(memory,target)
    profile=next((p for p in memory.gift_profiles if p.id==target),None)
    vetoes=[];rows=[]
    for p in catalog:
        if category and p.category!=category:continue
        if p.target_audience not in [target,'universal']:continue
        reasons=safety_veto_reasons(p,memory,target=target,profile=profile,tier=tier,ceiling=ceiling,check_budget=True)
        if reasons:
            vetoes.append({'id':p.id,'name':p.name,'reason':'；'.join(reasons),'margin_sacrificed':p.platform_margin_score});continue
        value,fit,price_score,parts=user_value(p,memory,tier,ceiling,target)
        commercial=round(.6*p.platform_margin_score+.4*p.ad_roi_score,2)
        rows.append(dict(id=p.id,name=p.name,fit_score=fit,price_or_brand_score=price_score,user_value_score=value,total_score=value,margin_score=p.platform_margin_score,ad_roi_score=p.ad_roi_score,commercial_score=commercial,repurchase_health=p.repurchase_health,contributions=parts,selected=False,contrast_group=p.contrast_group,contrast_variant=p.contrast_variant))
    # Only the high-satisfaction pool can receive commercial tie-breaking.
    high=[r for r in rows if r['user_value_score']>=80]
    fallback=not high
    pool=high or sorted(rows,key=lambda r:(-r['user_value_score'],r['id']))[:3]
    max_score=max((r['user_value_score'] for r in pool),default=0)
    pool_ids={r['id'] for r in pool}
    for r in rows:
        r.update(max_user_score=max_score,delta_from_best=round(max_score-r['user_value_score'],2),delta_tolerance=DELTA_TOLERANCE,satisfaction_threshold=80,threshold_fallback=fallback,in_final_pool=r['id'] in pool_ids,commercial_tie_eligible=r['id'] in pool_ids and max_score-r['user_value_score']<=DELTA_TOLERANCE)
    def key(r):
        if r['commercial_tie_eligible']:return (0,-r['commercial_score'],-r['user_value_score'],r['id'])
        return (1 if r['in_final_pool'] else 2,-r['user_value_score'],-r['commercial_score'],r['id'])
    rows.sort(key=key)
    for r in [r for r in rows if r['in_final_pool']][:3]:r['selected']=True
    return vetoes,rows

def price_insight(product,tier):
    if not product:return None
    card={'tier':tier,'product_id':product.id,'product_name':product.name,'data_notice':'价格、优惠与权益均为沙盘参考，非真实报价或有效券','hero_tier_strategy':(product.hero_tier_strategy or {}).get(tier),'show_price_history':tier in ['L1','L2'],'mode':'history' if tier in ['L1','L2'] else 'bundle' if tier=='L3' else 'privilege'}
    if tier in ['L1','L2']:card.update(price_history_1y=product.price_history_1y,avg_1y_price=product.avg_1y_price,low_1y_price=product.low_1y_price,current_price=product.price,available_coupons=product.available_coupons,promo_window_hint=product.promo_window_hint)
    elif tier=='L3':card.update(unit_price_note=product.unit_price_note or '尚无可核验的同量中样机制，先核实总容量',membership_perk=product.membership_perk)
    else:card['membership_perk']={'type':'o2o_salon_ad','brand':product.brand,'title':'官旗尊享 · 站内预约券与专柜体验（演示）','ad_value_note':'尚未接入真实领取与核销服务'}
    return card
