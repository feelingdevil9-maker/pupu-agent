import type {AgentTurnResponse,FeedSignals,State,UserMemory} from '../types/agent';

interface CapturedTurn{
 key:string;
 mode:string;
 trigger_type:string|null;
 message:string;
 keywords?:string[];
 response:AgentTurnResponse;
 updated_memory:UserMemory;
}

interface StaticBundle{
 state:State;
 turns:CapturedTurn[];
}

let cachedBundle:StaticBundle|null=null;
let liveMemory:UserMemory|null=null;
let liveFeed:FeedSignals|null=null;

function clone<T>(v:T):T{return JSON.parse(JSON.stringify(v))}

async function loadBundle():Promise<StaticBundle>{
 if(cachedBundle)return cachedBundle;
 const mod=await import('../data/staticDemoBundle.json');
 cachedBundle=(mod.default||mod) as StaticBundle;
 liveMemory=clone(cachedBundle.state.memory);
 liveFeed=clone(cachedBundle.state.feed_signals);
 return cachedBundle;
}

function matchTurn(bundle:StaticBundle,message:string,mode:string,triggerType?:string|null):{turn:CapturedTurn|null;exact:boolean}{
 if(triggerType){
  const byTrigger=bundle.turns.find(t=>t.trigger_type===triggerType);
  if(byTrigger)return{turn:byTrigger,exact:true};
 }
 const clean=message.trim();
 const byExact=bundle.turns.find(t=>t.message.trim()===clean&&t.mode===mode)||bundle.turns.find(t=>t.message.trim()===clean);
 if(byExact)return{turn:byExact,exact:true};

 if(clean.includes('模拟收货3天反馈')){
  const neg=clean.includes('不舒服')||clean.includes('黑榜')||clean.includes('闷痘')||clean.includes('搓泥')||clean.includes('晕香');
  const fb=bundle.turns.find(t=>t.key===(neg?'extra:feedback_negative':'extra:feedback_positive'));
  if(fb)return{turn:fb,exact:true};
 }

 const lower=clean.toLowerCase();
 let best:CapturedTurn|null=null;
 let bestScore=0;
 for(const t of bundle.turns){
  let score=t.mode===mode?2:0;
  for(const kw of t.keywords||[]){
   if(kw&&lower.includes(kw.toLowerCase()))score+=3;
  }
  if(t.mode==='gift:mom'&&(lower.includes('妈妈')||lower.includes('长辈')))score+=4;
  if(t.mode==='gift:bestie'&&(lower.includes('闺蜜')||lower.includes('朋友')))score+=4;
  if(lower.includes('500')&&t.message.includes('500'))score+=2;
  if(lower.includes('娇兰')&&t.key==='extra:budget500_antiaging')score+=3;
  if(score>bestScore){bestScore=score;best=t}
 }
 if(best&&bestScore>=4)return{turn:best,exact:false};
 return{turn:null,exact:false};
}

function fallbackStaticTurn(bundle:StaticBundle,message:string):AgentTurnResponse{
 const labels=bundle.state.scenarios.example_labels.slice(0,6).map(x=>`「${x}」`).join('、');
 return{
  reply_markdown:`我是扑扑～现在打开的是**纯静态离线演示版**（没有连接后端大模型算力，所以没法对「${message.slice(0,28)}」做实时自由推理）。\n\n你可以直接点下面任意预设场景芯片（${labels}），或者点页面上方的 4 颗主动提醒胶囊、切换「自用梳妆台 / 送妈妈 / 送闺蜜」、展开右上角「商业策略透视」，都能完整体验扑扑真实抓包保留的全套决策与排雷结果！\n\n如果想体验任意自由提问的实时 AI 推理，可以在 GitHub 仓库下载代码后运行 \`./start.sh\`。`,
  zero_cost_advice:null,
  denoised_card:null,
  price_insight_card:null,
  budget_bundle_card:null,
  ingredient_checks:[],
  recommended_items:[],
  companion_item:null,
  routine_schedule:[],
  gift_card:null,
  memory_updates:[],
  memory_evolution_notice:null,
  strategy_telemetry:{
   vetoed_items:[],
   inferred_signals:{budget_ceiling:500,price_sensitivity_tier:'L2',white_label_tolerance:'medium',target:'self',delta_tolerance:5,satisfaction_threshold:80,active_episodes:[]},
   ranked_candidates:[],
   douyin_feed_signals:{},
   token_usage:{prompt_tokens:0,completion_tokens:0,total_tokens:0,rule_filtered_count:0,catalog_total_count:1500,l0_category_count:0,l0_price_pruned_count:0,l0_after_price_count:0,l1_vetoed_count:0,l1_safe_count:0,retrieval_scope:'静态演示内置引导',recalled_count:0,vetoed_count:0,llm_context_sku_count:0,retrieval_ms:0,per_call_usage:[]},
   eval_metrics:{latency_ms:120,tool_calls_total:1,tool_calls_succeeded:1,tool_success_rate:1,degraded_fallback_used:false,degradation_reasons:[],short_term_compressed:false,session_turn_count:1,tool_trace:[{tool:'static_demo_matcher',succeeded:true}]}
  }
 };
}

export async function handleStaticApi<T>(path:string,body?:unknown):Promise<T>{
 const bundle=await loadBundle();
 if(path==='/state'){
  return{...clone(bundle.state),memory:clone(liveMemory!),feed_signals:clone(liveFeed!)} as unknown as T;
 }
 if(path==='/memory'){
  const incoming=clone(body as UserMemory);
  const beforeIds=new Set((liveMemory?.vanity_items||[]).map(v=>v.sku_id));
  if(incoming.vanity_items.some(v=>v.sku_id&&!beforeIds.has(v.sku_id))){
   liveFeed={stop_feed_signal:true,reason:'商品已加入梳妆台，停止同类重复推荐'};
  }
  liveMemory=incoming;
  return clone(liveMemory) as unknown as T;
 }
 if(path==='/memory/reset'){
  liveMemory=clone(bundle.state.memory);
  liveFeed=clone(bundle.state.feed_signals);
  return clone(liveMemory) as unknown as T;
 }
 if(path==='/triggers/mute'){
  const triggerType=(body as {trigger_type?:string})?.trigger_type;
  if(triggerType&&liveMemory&&!liveMemory.muted_trigger_types.includes(triggerType)){
   liveMemory={...liveMemory,muted_trigger_types:[...liveMemory.muted_trigger_types,triggerType]};
  }
  return clone(liveMemory!) as unknown as T;
 }
 if(path==='/feed/event'){
  const action=(body as {action?:string})?.action;
  liveFeed={stop_feed_signal:true,reason:action==='purchased'?'用户已购，停止同类重复推荐':'用户拒绝本轮推荐，停止同类重复推荐'};
  return clone(liveFeed) as unknown as T;
 }
 if(path==='/settings/test'){
  throw new Error('当前处于纯静态离线演示模式，不支持实时测试模型连接；如需实时推理请运行仓库 ./start.sh');
 }
 if(path==='/chat'){
  const payload=body as {message:string;mode:string;trigger_type?:string|null};
  await new Promise(r=>setTimeout(r,550));
  const {turn,exact}=matchTurn(bundle,payload.message,payload.mode,payload.trigger_type);
  if(!turn){
   return fallbackStaticTurn(bundle,payload.message) as unknown as T;
  }
  const resp=clone(turn.response);
  if(!exact){
   resp.reply_markdown=`> *静态演示提示：当前为离线静态版（未连大模型），为你匹配了最相近的真实运行案例结果：*\n\n${resp.reply_markdown}`;
  }
  if(liveMemory){
   const u=turn.updated_memory;
   liveMemory={
    ...liveMemory,
    likes:u.likes?.length?clone(u.likes):liveMemory.likes,
    dislikes:u.dislikes?.length?clone(u.dislikes):liveMemory.dislikes,
    active_episodes:u.active_episodes?.length?clone(u.active_episodes):liveMemory.active_episodes,
    drift_candidates:u.drift_candidates?.length?clone(u.drift_candidates):liveMemory.drift_candidates,
    evolution_history:u.evolution_history?.length?clone(u.evolution_history):liveMemory.evolution_history,
   };
  }
  return resp as unknown as T;
 }
 throw new Error('不支持的演示请求：'+path);
}
