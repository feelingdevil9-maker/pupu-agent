from time import perf_counter
from backend.engine.commerce_ranker import safety_veto_reasons
from backend.engine.memory_evolution import resolve_effective_profile

SEMANTIC_MAP={
    '修护':['神经酰胺','泛醇','积雪草','修护','屏障','舒缓'],
    '泛红':['神经酰胺','泛醇','积雪草','舒缓'],
    '维稳':['神经酰胺','泛醇','积雪草','烟酰胺'],
    '熬夜':['高浓度VC','烟酰胺','双抗','多肽'],
    '提亮':['高浓度VC','烟酰胺'],
    '去黄':['高浓度VC','烟酰胺'],
    '抗老':['多肽','玻色因','视黄醇'],
    '抗初老':['多肽','玻色因','双抗'],
    '紧致':['多肽','玻色因'],
    '控油':['水杨酸','烟酰胺','混油','无油'],
    '闭口':['水杨酸','混油'],
    '不闷痘':['轻盈','无油','混油','泛醇'],
    '闷痘':['轻盈','无油','混油'],
    '温和':['神经酰胺','泛醇','积雪草','氨基酸','温和'],
    '淡香':['茶香','白茶','淡香','清淡'],
    '通勤':['茶香','白茶','木质','日常'],
    '不搓泥':['成膜剂','保湿','轻薄'],
}


def retrieve(catalog,intent,memory,target='self',budget=None,limit=25):
    start=perf_counter();words=[w for w in intent.raw_product_keywords if w.strip()]
    query_text=' '.join(words)
    def named_match(p):return p.id in intent.mentioned_product_ids or any(w==p.name or p.name in w or any(a and a.lower() in w.lower() and (p.domain==intent.target_domain or w.lower()==a.lower() or p.brand.lower() in w.lower()) for a in p.aliases) for w in words)
    named=[p for p in catalog if named_match(p)]
    named.sort(key=lambda p:(bool(intent.needed_category and p.category!=intent.needed_category),p.price_tier!=(intent.detected_price_tier or memory.price_sensitivity_tier)))
    named=named[:2]
    category=intent.needed_category or (named[0].category if named else None)
    domain=named[0].domain if named else intent.target_domain
    if not category:category=({'skincare':'skincare_gift','makeup':'makeup_gift','fragrance':'fragrance_gift'} if target!='self' else {'skincare':'cream','makeup':'base_makeup','fragrance':'niche_perfume'}).get(domain,'cream')

    profile=next((p for p in memory.gift_profiles if p.id==target),None)
    tier=profile.price_sensitivity_tier if profile else (intent.detected_price_tier or memory.price_sensitivity_tier)
    budget_ceiling=budget or memory.budget_ceiling
    price_cap=budget_ceiling*1.15

    # Stage L0: Category + Audience + Hard Budget Filter (never pass over-budget luxury SKUs into safety/recall)
    cat_pool=[p for p in catalog if p.category==category and p.target_audience in [target,'universal']]
    l0_in_budget=[p for p in cat_pool if p.price<=price_cap]
    l0_price_pruned_count=len(cat_pool)-len(l0_in_budget)
    in_budget_ids={p.id for p in l0_in_budget}
    # Explicitly user-named SKUs bypass L0 price drop ONLY for point-query auditing.
    audit_pool=l0_in_budget+[p for p in named if p.id not in in_budget_ids]

    # Stage L1: Deterministic Safety & Minefield Veto on price-eligible candidates only
    l1_safe=[];l1_vetoes=[]
    for p in audit_pool:
        reasons=safety_veto_reasons(p,memory,target=target,profile=profile,tier=tier,ceiling=budget_ceiling,check_budget=p.id not in in_budget_ids)
        if reasons:
            l1_vetoes.append({'id':p.id,'name':p.name,'reason':'；'.join(reasons),'margin_sacrificed':p.platform_margin_score})
        else:
            l1_safe.append(p)

    # Stage L2: Three-Path Hybrid Retrieval (Exact/Alias Trie + Sparse BM25/Profile + Semantic Feel) over L1-safe pool
    active_likes=memory.likes if target!='self' else resolve_effective_profile(memory)['effective_likes']
    semantic_targets=[tag for cue,tags in SEMANTIC_MAP.items() if cue in query_text for tag in tags]
    path_hits={'exact_alias_hits':0,'bm25_tag_hits':0,'semantic_feel_hits':0,'contrast_pairs':0}

    def score(p):
        exact=1000 if p in named else 0
        sparse=sum(15 for w in words if w in ' '.join([p.name,p.brand,*p.key_actives,*p.aliases]))
        sparse+=sum(3 for tag in active_likes if tag in p.key_actives)
        sparse+=6 if p.is_hero_sku else (4 if p.is_anchor_sku else 0)
        sparse+=10 if p.price_tier==tier or (p.is_hero_sku and tier in p.cross_tiers) else 0
        if intent.intent=='membership_benefit' and p.brand in memory.favorite_brands:sparse+=30
        blob=' '.join([p.name,*p.key_actives,*p.denoised_pros,*p.skin_fit])
        semantic=sum(5 for t in semantic_targets if t in blob)
        return exact+sparse+semantic,exact>0,sparse>0,semantic>0

    scored=[];score_meta={}
    for p in l1_safe:
        val,e_hit,b_hit,s_hit=score(p)
        scored.append((val,p));score_meta[p.id]=(e_hit,b_hit,s_hit)
    scored.sort(key=lambda item:(-item[0],item[1].id))

    chosen=[];chosen_ids=set()
    by_group={}
    for p in l1_safe:
        if p.contrast_group:by_group.setdefault(p.contrast_group,[]).append(p)

    def insert(p,allow_pair=True):
        if len(chosen)>=limit or p.id in chosen_ids:return
        chosen.append(p);chosen_ids.add(p.id)
        e_hit,b_hit,s_hit=score_meta.get(p.id,(False,False,False))
        if e_hit:path_hits['exact_alias_hits']+=1
        if b_hit:path_hits['bm25_tag_hits']+=1
        if s_hit:path_hits['semantic_feel_hits']+=1
        if allow_pair and p.contrast_group:
            for twin in by_group.get(p.contrast_group,[]):
                if twin.id not in chosen_ids and len(chosen)<limit:
                    chosen.append(twin);chosen_ids.add(twin.id);path_hits['contrast_pairs']+=1

    for p in named:
        if any(x.id==p.id for x in l1_safe):insert(p)
    # Attach explicitly named point-query veto items BEFORE filling remaining slots so len(chosen) <= limit.
    l1_safe_ids={p.id for p in l1_safe}
    for p in named:
        if p.id not in l1_safe_ids and p.id not in chosen_ids and len(chosen)<limit:
            chosen.append(p);chosen_ids.add(p.id)
    for _,p in scored:insert(p)

    stats={
        'catalog_total_count':len(catalog),
        'l0_category_count':len(cat_pool),
        'l0_price_pruned_count':l0_price_pruned_count,
        'l0_after_price_count':len(l0_in_budget),
        'l1_vetoed_count':len(l1_vetoes),
        'l1_safe_count':len(l1_safe),
        'l1_vetoes':l1_vetoes,
        'recalled_count':len(chosen),
        'retrieval_scope':'single_category_funnel',
        'funnel_paths':path_hits,
        'retrieval_ms':round((perf_counter()-start)*1000,3),
    }
    return chosen,stats,category,named
