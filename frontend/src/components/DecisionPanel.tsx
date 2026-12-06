import {ShieldCheck,Plus,Sun,Moon,Sparkles} from 'lucide-react';
import {motion} from 'motion/react';
import type {AgentTurnResponse,ProductSKU,FeedSignals} from '../types/agent';
import {PriceInsightCard} from './PriceInsightCard';
export function DecisionPanel({response,add,busy,showAlternatives,feedSignals,onDecline}:{response:AgentTurnResponse|null;add:(p:ProductSKU)=>void;busy:boolean;showAlternatives:boolean;feedSignals:FeedSignals;onDecline:()=>void}){
 const sig=response?.strategy_telemetry.inferred_signals;
 const tier=sig?.price_sensitivity_tier;
 const bundle=response?.budget_bundle_card;
 const evo=response?.memory_evolution_notice as {type?:string;label?:string;summary?:string;prompt?:string}|null|undefined;
 const vetoes=response?.strategy_telemetry.vetoed_items||[];

 function scenarioBadges(){
  if(!sig)return [];
  const list:{label:string;tone?:'warm'|'sage'|'rose'}[]=[];
  const targetMap:Record<string,string>={self:'个人日常把关',mom:'妈妈礼赠独立档案',bestie:'闺蜜礼赠独立档案'};
  list.push({label:targetMap[sig.target]||'专属把关',tone:'warm'});
  const tierRule=tier==='L4'?'尊享礼遇 · 会员节与专柜权益':tier==='L3'?'专柜买赠 · 算清实际总容量':'近一年大促走势对比防买贵';
  list.push({label:tierRule,tone:'sage'});
  if(bundle){
   list.push({label:`整套配齐 · 跳过${bundle.skipped_existing_slots.length}件已有`,tone:'sage'});
  }else if(evo?.type==='episode_active'||sig.active_episodes?.length){
   list.push({label:`近期状态：${evo?.label||sig.active_episodes?.[0]}`,tone:'rose'});
  }else if(evo?.type==='baseline_promoted'){
   list.push({label:'肤质档案已温和更新',tone:'rose'});
  }else if(vetoes.length){
   list.push({label:`已帮你避开 ${vetoes.length} 款不适配或高风险品`,tone:'warm'});
  }
  return list;
 }

 function product(p:ProductSKU,extra=false){
  return <motion.div className="product" key={p.id} initial={{opacity:0,y:8}} animate={{opacity:1,y:0}} transition={{duration:.25,ease:[.22,1,.36,1]}}>
   <div className="product-top"><div className={'product-bottle '+p.domain}><i/></div><div><small>{p.brand} {p.is_hero_sku?'· 热门单品档案':''}</small><h4>{p.name}</h4>{tier==='L4'?<small>官方规格与权益优先 · 以专柜实际信息为准</small>:<b>¥{p.price} <small>参考价</small></b>}</div></div>
   {extra&&<p className="companion-note">{p.companion_reason}</p>}
   <p>{p.denoised_pros[0]}</p>
   <p className="muted">小缺点：{p.denoised_cons.join('；')}</p>
   <details className="review-details"><summary>查看配方 / 色调 / 香调档案</summary><p className="small muted">{p.full_ingredients_highlight.join(' · ')||'香水档案以香调为主，完整配方待核实'}</p>{p.makeup_profile&&<p className="small muted">{p.makeup_profile.finish} · {p.makeup_profile.tone_fit.join(' / ')} · {p.makeup_profile.pilling_risk_with_silicone?'需注意与高硅防晒叠加':'仍需局部试妆'}</p>}{p.fragrance_profile&&<p className="small muted">{p.fragrance_profile.notes}；场景：{p.fragrance_profile.occasions.join(' / ')}</p>}<p className="data-note">{p.data_source}</p></details>
   {!p.category.endsWith('_gift')&&<button disabled={busy} className="add-product" onClick={()=>add(p)}><Plus size={13}/> 加入我的梳妆台</button>}
  </motion.div>;
 }

 const turnKey=response?`${response.strategy_telemetry.eval_metrics.latency_ms}-${response.recommended_items[0]?.id||bundle?.total_price||'none'}`:'empty';

 return <aside className="decision">
  <div className="section-label">为你整理的决策笔记 <Sparkles size={14}/></div>
  <h2>把选择，看清楚</h2>
  <p className="muted small">护肤、彩妆、香氛，每份建议都有依据。</p>
  {feedSignals.stop_feed_signal&&<motion.div className="feed-stopped" initial={{opacity:0,y:6}} animate={{opacity:1,y:0}}>已停止同类重复推荐<small>{feedSignals.reason}</small></motion.div>}
  {response&&<motion.div key={turnKey} initial={{opacity:0,y:10}} animate={{opacity:1,y:0}} transition={{duration:.3,ease:[.22,1,.36,1]}}>
   <section className="strategy-banner">
    <span className="eyebrow">本轮为你考虑的思路</span>
    <div className="strategy-pills">{scenarioBadges().map((b,idx)=><motion.span key={b.label} className={'strategy-pill '+(b.tone||'warm')} initial={{opacity:0,scale:.92}} animate={{opacity:1,scale:1}} transition={{delay:idx*.05,duration:.2}}>{b.label}</motion.span>)}</div>
    {evo?.prompt&&<p className="evo-hint">{evo.prompt}</p>}
   </section>

   {bundle&&<motion.section className="budget-bundle" initial={{opacity:0,y:8}} animate={{opacity:1,y:0}} transition={{delay:.04}}>
    <span className="eyebrow">一份预算 · 整套搭好</span>
    <h3>固定额度整套搭配</h3>
    <div className="bundle-total"><b>¥{bundle.total_price}</b><span> / ¥{bundle.budget_limit}</span></div>
    <div className="budget-bar" role="progressbar" aria-label="整套预算使用" aria-valuenow={bundle.total_price} aria-valuemax={bundle.budget_limit}><motion.div className="budget-bar-fill" initial={{width:0}} animate={{width:Math.min(100,Math.round(bundle.total_price/Math.max(1,bundle.budget_limit)*100))+'%'}} transition={{duration:.65,ease:[.22,1,.36,1]}}/></div>
    <p className="small muted">{bundle.complete?'已满足总预算与组合无冲突要求':'暂未找到能完整满足要求的组合'} · 余量 ¥{bundle.remaining_budget}</p>
    {bundle.skipped_existing_slots.map(skip=><div className="bundle-skip" key={skip.slot}>✓ {skip.items.join('、')}<small>{skip.reason}</small></div>)}
    <p className="small muted">{bundle.allocation_note}</p>
    {bundle.items.map(item=><div className="bundle-slot" key={item.id}><div><b>{item.name}</b><span>¥{item.price}</span></div><small>{item.allocation_reason} · 参考分配 ¥{item.allocated_budget}</small><p>{item.denoised_cons[0]}</p><button disabled={busy} className="add-product" onClick={()=>add(item)}><Plus size={13}/>加入梳妆台</button></div>)}
    <p className="data-note">{bundle.data_notice}</p>
   </motion.section>}

   {response.strategy_telemetry.eval_metrics.degraded_fallback_used&&<div className="degraded-banner">当前由本地规则先行把关，为你整理客观参考结论。</div>}

   <section><h3>跨品类安全与适配检查 <ShieldCheck size={15}/></h3>{response.ingredient_checks.map((c,i)=><motion.div key={i} className="check-row" initial={{opacity:0,x:-4}} animate={{opacity:1,x:0}} transition={{delay:i*.04}}><span className={'signal '+c.level}/><div><b>{c.target_name}</b><small>{{skincare_ingredient:'成分配伍',makeup_pilling_tone:'底妆 / 色号',fragrance_migraine:'香调 / 晕香',safety_veto:'个人雷区'}[c.check_domain]}</small><p>{c.reason}</p><small>{c.action_advice}</small></div></motion.div>)}{!response.ingredient_checks.length&&<p className="muted small">尚无可核验的点名单品，请补充完整商品名。</p>}</section>

   {response.denoised_card&&<section><span className="eyebrow">去噪真相卡 · 合成评论样本</span><h3>{response.denoised_card.title}</h3><p className="hype-quote">话术：“{response.denoised_card.marketing_hype}”</p>{response.denoised_card.pros.map(t=><p key={t}>＋ {t}</p>)}{response.denoised_card.cons.map(t=><p key={t} className="muted">△ {t}</p>)}<div className="risk-facts"><span>模拟水军 {Math.round(response.denoised_card.fake_review_ratio*100)}%</span><span>模拟退货 {response.denoised_card.return_rate_pct}%</span></div><details className="review-details"><summary>看看同肤质评价对比与判定依据</summary>{response.denoised_card.review_samples.map((r,i)=><article className={'review-sample '+r.tag} key={i}><span>{{trusted:'有细节的体验样本 · 含真实边界',suspected_fake:'疑似模板水军样本'}[r.tag]}</span><p>{r.text}</p><small>{r.reason}</small></article>)}<p className="data-note">这些样本用于演示判断依据，不能证明真实用户刷单。</p></details><p className="data-note">{response.denoised_card.data_notice}</p></section>}

   {response.price_insight_card&&<PriceInsightCard card={response.price_insight_card}/>}

   {showAlternatives&&!bundle&&<section><h3>贴合你的备选推荐 <span>{response.recommended_items.length}</span></h3>{!response.recommended_items.length&&<p className="muted">没有符合本轮安全与预算条件的商品，请补充需求。</p>}{response.recommended_items.map(p=>product(p))}{response.companion_item&&<div className="companion"><span className="eyebrow">缺口才出现的搭子 · 可跳过</span>{product(response.companion_item,true)}</div>}{!!response.recommended_items.length&&<button disabled={busy} className="text-btn" onClick={onDecline}>这轮不买了，停止同类推荐</button>}</section>}

   {!!response.routine_schedule.length&&<section><h3>让瓶瓶罐罐好好相处</h3>{response.routine_schedule.map(r=><div className="routine" key={r.time}><b>{r.time==='早间'?<Sun size={15}/>:<Moon size={15}/>} {r.time}</b><p>{r.steps.join(' → ')||'简化护理，等待进一步确认'}</p></div>)}</section>}

   {response.gift_card&&<section className="gift-card"><span className="eyebrow">一份用心的好礼</span><h3>{response.gift_card.main_gift}</h3><p>{response.gift_card.emotional_extra}</p><blockquote>“{response.gift_card.card_message}”</blockquote><small>{response.gift_card.avoidance}</small></section>}
  </motion.div>}
 </aside>;
}