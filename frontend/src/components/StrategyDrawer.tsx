import {motion} from 'motion/react';
import type {AgentTurnResponse,FeedSignals} from '../types/agent';
import {tierLabels} from '../config/brand';
export function StrategyDrawer({response,feedSignals}:{response:AgentTurnResponse|null;feedSignals:FeedSignals}){
 const t=response?.strategy_telemetry;const e=t?.eval_metrics;
 const evo=response?.memory_evolution_notice as {type?:string;label?:string;summary?:string}|null|undefined;
 const isBundle=!!response?.budget_bundle_card;
 const tier=t?.inferred_signals.price_sensitivity_tier;
 const tu=t?.token_usage;
 const activeMatrix=[
  {key:'检索漏斗',val:`L0 先筛价位(剔超预算 ${tu?.l0_price_pruned_count||0}) → L1 价位内排雷 → L2 混合召回 → L3 无损精排`},
  {key:'安全护栏',val:`同价位一票否决 ${t?.vetoed_items.length||0} 款 + 零词元事实验证`},
  {key:'定价视角',val:tier==='L4'?'L4 隐藏比价折线 · 品牌会员节品效权益':tier==='L3'?'L3 官旗买赠折算克单价':'L1–L2 展现1年大促梯度曲线'},
  {key:'排序配比',val:isBundle?'固定总预算跳过已有 · 约65%核心功效分配':'效用优先平手择优（用户分 ≥80 且分差 ≤5.0）'},
  {key:'记忆状态',val:evo?.summary||(t?.inferred_signals.active_episodes?.length?`情景隔离中：${t.inferred_signals.active_episodes.join('、')}`:'常规三层基线生效（无情景覆盖）')},
 ];
 const targetLabel:Record<string,string>={self:'个人自用',mom:'礼赠妈妈',bestie:'礼赠闺蜜'};
 const tolLabel:Record<string,string>={low:'低（偏爱大牌）',medium:'中（谨慎接受）',high:'高（乐于尝试新锐）'};
 return <aside className="decision strategy">
  <div className="section-label">商业决策与后台评估透视 <span className="live-dot"/></div>
  <h2>决策透明与智能体评估舱</h2>
  <p className="muted small">后台运行态视角 · 用户满意优先，极小分差内择优</p>
  {!t?<div className="decision-empty"><h3>等待一次真实决策</h3><p>完成一轮对话后，这里将展开后台隐性消费分级（L1–L4）、一票否决账本、无损择优打分与耗时消耗。</p></div>:<>
   <motion.section initial={{opacity:0,y:6}} animate={{opacity:1,y:0}} transition={{duration:.25}}>
    <span className="eyebrow">00 / 场景策略路由矩阵</span>
    <h3>本轮场景策略路由</h3>
    <div className="strategy-matrix">{activeMatrix.map((row,idx)=><motion.div key={row.key} className="matrix-row" initial={{opacity:0,x:-4}} animate={{opacity:1,x:0}} transition={{delay:idx*.04}}><b>{row.key}</b><span>{row.val}</span></motion.div>)}</div>
   </motion.section>

   <motion.section initial={{opacity:0,y:6}} animate={{opacity:1,y:0}} transition={{delay:.05}}>
    <span className="eyebrow">01 / 安全与风控一票否决（仅价位内审计）</span>
    <h3>L1 价位内排雷 · 否决清单 <span>{t.vetoed_items.length}</span></h3>
    {!!t.token_usage.l0_price_pruned_count&&<p className="muted small">L0 前置已剪除超预算 SKU <b>{t.token_usage.l0_price_pruned_count}</b> 款（不污染雷区与上下文）</p>}
    {t.vetoed_items.slice(0,6).map((p,i)=><motion.div key={p.id} className="veto" initial={{opacity:0}} animate={{opacity:1}} transition={{delay:i*.03}}><b>{p.name}</b><p>{p.reason}</p><small>放弃毛利分 <strong>{p.margin_sacrificed}</strong></small></motion.div>)}
    {t.vetoed_items.length>6&&<details className="review-details"><summary>展开其余 {t.vetoed_items.length-6} 条同价位否决记录</summary>{t.vetoed_items.slice(6).map(p=><div key={p.id} className="veto"><b>{p.name}</b><p>{p.reason}</p><small>放弃毛利分 <strong>{p.margin_sacrificed}</strong></small></div>)}</details>}
    {!t.vetoed_items.length&&<p className="muted">同价位候选均通过安全规则</p>}
   </motion.section>

   <motion.section initial={{opacity:0,y:6}} animate={{opacity:1,y:0}} transition={{delay:.1}}>
    <span className="eyebrow">02 / 后台隐性消费分级（前台不外露）</span>
    <h3>动态消费信号与分层</h3>
    <div className="tier-badge"><b>{t.inferred_signals.price_sensitivity_tier}</b>{tierLabels[t.inferred_signals.price_sensitivity_tier]}</div>
    <div className="signal-values"><span>预算天花板<b>¥{t.inferred_signals.budget_ceiling}</b></span><span>新锐接受度<b>{tolLabel[t.inferred_signals.white_label_tolerance]||t.inferred_signals.white_label_tolerance}</b></span></div>
    <small>服务对象：{targetLabel[t.inferred_signals.target]||t.inferred_signals.target}{t.inferred_signals.active_episodes?.length?` · 活跃情景：${t.inferred_signals.active_episodes.join('、')}`:''}</small>
   </motion.section>

   <motion.section initial={{opacity:0,y:6}} animate={{opacity:1,y:0}} transition={{delay:.15}}>
    <span className="eyebrow">03 / 效用优先无损商业择优</span>
    <h3>第二道排序 · 高满意，才择优</h3>
    <p className="boundary-note">满意度 ≥80；仅与最高用户分相差 ≤5 分时按商业分排序。商业分不加入用户分。</p>
    <div className="legend"><span>● 人货匹配</span><span>● 价格 / 品牌权益</span><span>● 复购</span></div>
    {t.ranked_candidates.map((r,i)=><motion.div className={'rank '+(r.commercial_tie_eligible?'tie-eligible':'tie-excluded')} key={r.id} initial={{opacity:0,y:6}} animate={{opacity:1,y:0}} transition={{delay:i*.04}}>
     <div><b>{String(i+1).padStart(2,'0')} {r.name}</b><strong>{r.user_value_score}</strong></div>
     <div className="stacked">{r.contributions.map((v,j)=><motion.span key={j} initial={{width:0}} animate={{width:v+'%'}} transition={{duration:.55,delay:.1+i*.04,ease:[.22,1,.36,1]}}/>)}</div>
     <div className="rank-meta"><span>商业分 {r.commercial_score}</span><span>差 {Math.max(0,r.delta_from_best).toFixed(2)} 分</span></div>
     <small>{r.threshold_fallback?'高满意池为空，按用户分取前3；':''}{r.commercial_tie_eligible?'在无损区间 · 可商业择优':r.in_final_pool?'区间外 · 禁止高佣越级':'低于高满意门槛'}{r.selected?' · 已选':''}</small>
    </motion.div>)}
    {!t.ranked_candidates.length&&<p className="muted small">没有通过第一道安全筛选的候选</p>}
   </motion.section>

   <section><span className="eyebrow">04 / 推荐流与会员节反哺</span><h3>视频流止损与会员承接</h3>{feedSignals.stop_feed_signal&&<div className="feed-stopped">已停止重复曝光<small>{feedSignals.reason}</small></div>}<pre>{JSON.stringify({...t.douyin_feed_signals,...(feedSignals.stop_feed_signal?{stop_feed_signal:true,stop_reason:feedSignals.reason,boost_brand:[]}: {})},null,2)}</pre></section>

   <section><span className="eyebrow">05 / 智能体五层运行态</span><h3>多级筛选漏斗、耗时与消耗账本</h3><div className="runtime-grid"><span>端到端耗时<b>{((e?.latency_ms||0)/1000).toFixed(1)}s</b></span><span>工具成功率<b>{Math.round((e?.tool_success_rate||0)*100)}%</b></span><span>本地保底<b>{e?.degraded_fallback_used?'已启用':'未触发'}</b></span><span>短期记忆<b>{e?.short_term_compressed?'已压缩':'最近'+(e?.session_turn_count||0)+'轮'}</b></span></div>{e?.degradation_reasons.map(r=><p className="data-note" key={r}>{r}</p>)}<details className="review-details"><summary>工具调用轨迹 {e?.tool_calls_succeeded}/{e?.tool_calls_total}</summary>{e?.tool_trace.map((trace,i)=><p className="small muted" key={i}>{trace.succeeded?'✓':'△'} {trace.tool}</p>)}</details><div className="funnel-strip"><span>全库<b>{t.token_usage.catalog_total_count}</b></span><span>→</span><span>L0 筛价位后<b>{t.token_usage.l0_after_price_count??'-'}</b><small>剔超预算{t.token_usage.l0_price_pruned_count??0}</small></span><span>→</span><span>L1 过雷区<b>{t.token_usage.l1_safe_count??'-'}</b><small>拦{t.token_usage.vetoed_count}</small></span><span>→</span><span>L2 召回<b>{t.token_usage.recalled_count}</b></span><span>→</span><span>精排入文<b>{t.token_usage.llm_context_sku_count}</b></span></div><p className="muted small">本地漏斗筛选 {t.token_usage.retrieval_ms} 毫秒 · 零词元消耗</p><div className="token-total">{t.token_usage.total_tokens??'部分未报告'} <small>总词元</small></div><p className="muted small">输入 {t.token_usage.prompt_tokens??'未完整报告'} / 输出 {t.token_usage.completion_tokens??'未完整报告'}</p><small>超时请求可能已计费；未知用量不记为 0。</small></section>
  </>}
 </aside>;
}