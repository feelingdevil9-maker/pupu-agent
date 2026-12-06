"""Bounded beam search for strict total-budget, inventory-aware, pairwise-safe bundles."""
from backend.schemas import VanityItem
from backend.engine.ingredient_rules import check_product
from backend.engine.commerce_ranker import rank_products
ALLOWED={'cleanser','toner','essence','cream','sunscreen','eye_cream','mask','base_makeup','lip','eye_cheek','perfume'}
CORE={'essence','cream','base_makeup'}

def context_with(memory,items,target='self'):
    context=memory.model_copy(deep=True)
    profile=next((p for p in memory.gift_profiles if p.id==target),None)
    if profile:context.skin_type=profile.skin_or_style;context.dislikes=profile.taboos;context.vanity_items=[]
    for p in items:context.vanity_items.append(VanityItem(sku_id=p.id,name=p.name,domain=p.domain,slot=p.slot,routine_time='AM_PM',key_actives=p.key_actives,added_at='bundle-plan'))
    return context

def plan_fixed_budget_bundle(catalog,memory,requested_slots,budget,target='self'):
    slots=list(dict.fromkeys(s for s in requested_slots if s in ALLOWED))
    skipped=[];needed=[]
    for slot in slots:
        owned=[v.name for v in memory.vanity_items if v.slot==slot and v.status=='active'] if target=='self' else []
        if owned:skipped.append({'slot':slot,'items':owned,'reason':'已有且充足，无需重买'})
        else:needed.append(slot)
    note='先跳过已有且充足的槽位；有基础槽位时约65%分配给核心功效，其余给基础护理。预算是上限，无需刻意花完。'
    result={'budget_limit':budget,'total_price':0,'remaining_budget':budget,'skipped_existing_slots':skipped,'allocation_note':note,'items':[],'requested_slots':slots,'complete':False,'unfilled_slots':needed,'examined_count':0,'data_notice':'组合价格与配方是策略沙盘参考，非真实交易报价'}
    if not slots:result['allocation_note']='请补充想配齐的具体槽位，例如洁面、精华和面霜。';return result,[],[]
    if not needed:result.update(complete=True,allocation_note='这些槽位已经有充足的在用单品，本轮无需购买。');return result,[],[]
    core=[s for s in needed if s in CORE];basic=[s for s in needed if s not in CORE]
    allocations={s:budget*(.65/len(core) if s in core else .35/len(basic)) for s in needed} if core and basic else {s:budget/len(needed) for s in needed}
    needed.sort(key=lambda s:(s not in CORE,s))
    raw_pools={s:[p for p in catalog if p.slot==s and p.target_audience in [target,'universal']] for s in needed}
    l0_category_count=sum(len(pool) for pool in raw_pools.values())
    # Stage L0 FIRST: Prune SKUs exceeding total basket budget before safety/veto checks (never surface ¥3000 luxury on a ¥500 budget).
    pools={s:[p for p in raw_pools[s] if p.price<=budget] for s in needed}
    l0_after_price_count=sum(len(pool) for pool in pools.values())
    l0_price_pruned_count=l0_category_count-l0_after_price_count
    # Precompute locally; no candidate or budget arithmetic is delegated to an LLM.
    result['examined_count']=l0_after_price_count
    result['funnel_stats']={
        'l0_category_count':l0_category_count,
        'l0_price_pruned_count':l0_price_pruned_count,
        'l0_after_price_count':l0_after_price_count,
    }
    safe_pools={};all_vetoes=[]
    for slot in needed:
        vetoes,rows=rank_products(pools[slot],memory,target=target,budget=budget)
        all_vetoes.extend(vetoes)
        safe_ids={r['id'] for r in rows if r['user_value_score']>=80}
        safe_pools[slot]=[p for p in pools[slot] if p.id in safe_ids]
        if not safe_pools[slot]:
            result['funnel_stats'].update(l1_vetoed_count=len(all_vetoes),l1_safe_count=sum(len(v) for v in safe_pools.values()))
            result['allocation_note']='当前预算、品牌层级与安全条件下无法配齐全部缺口，未自动降低满意度或绕过红灯。可调整预算或槽位。'
            return result,[],all_vetoes
    result['funnel_stats'].update(l1_vetoed_count=len(all_vetoes),l1_safe_count=sum(len(v) for v in safe_pools.values()))
    minimum={slot:min(p.price for p in safe_pools[slot]) for slot in needed}
    beam=[{'items':[],'cost':0,'utility':0,'commercial':0,'allocation_error':0,'rows':[]}]
    for index,slot in enumerate(needed):
        next_beam=[];reserve=sum(minimum[s] for s in needed[index+1:])
        for state in beam:
            cap=budget-state['cost']-reserve
            if cap<minimum[slot]:continue
            context=context_with(memory,state['items'],target)
            options=[p for p in safe_pools[slot] if p.price<=cap]
            _,rows=rank_products(options,context,target=target,budget=budget)
            # Each slot still respects the high-satisfaction and <=5-point tie boundary.
            eligible=[r for r in rows if r['user_value_score']>=80 and r['commercial_tie_eligible']]
            for row in eligible[:8]:
                p=next(p for p in options if p.id==row['id']);items=state['items']+[p]
                combined=context_with(memory,items,target)
                if any(c.level=='RED' for item in items for c in check_product(item,combined,'self')):continue
                next_beam.append({'items':items,'cost':state['cost']+p.price,'utility':state['utility']+row['user_value_score'],'commercial':state['commercial']+row['commercial_score'],'allocation_error':state['allocation_error']+abs(p.price-allocations[slot]),'rows':state['rows']+[row]})
        if not next_beam:
            result['allocation_note']='未找到能同时满足总预算、满意度门槛和组合内零红灯的整套方案，没有强行凑单。'
            return result,[],all_vetoes
        # Score allocation only after pure utility, so spending targets never override satisfaction.
        next_beam.sort(key=lambda state:(-state['utility'],state['allocation_error'],-state['commercial'],state['cost']))
        beam=next_beam[:32]
    best=beam[0]
    items=[{**p.model_dump(),'allocated_budget':round(allocations[p.slot]),'allocation_reason':'核心功效槽位优先' if p.slot in CORE else '基础消耗槽位，选择合格性价比款','user_value_score':row['user_value_score']} for p,row in zip(best['items'],best['rows'])]
    result.update(items=items,total_price=best['cost'],remaining_budget=budget-best['cost'],complete=True,unfilled_slots=[],ranking_rows=[{**row,'selected':True} for row in best['rows']])
    assert best['cost']<=budget
    return result,best['items'],all_vetoes
