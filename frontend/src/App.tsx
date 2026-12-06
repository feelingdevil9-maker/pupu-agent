import {useEffect,useState} from 'react';
import {AnimatePresence,MotionConfig,motion} from 'motion/react';
import {HeaderBar} from './components/HeaderBar';
import {SettingsModal} from './components/SettingsModal';
import {ProactiveBar} from './components/ProactiveBar';
import {SidebarMemory} from './components/SidebarMemory';
import {ChatWorkspace} from './components/ChatWorkspace';
import {DecisionPanel} from './components/DecisionPanel';
import {StrategyDrawer} from './components/StrategyDrawer';
import {brand} from './config/brand';
import {api} from './api/client';
import type {State,Config,Mode,Message,AgentTurnResponse,UserMemory,ProductSKU,Trigger,VanityItem,FeedSignals} from './types/agent';
const defaults:Config={base_url:'https://open.bigmodel.cn/api/paas/v4',api_key:'',model:'glm-5.3-flash'};
function storedConfig(){try{return {...defaults,...JSON.parse(localStorage.getItem('glowpa-config')||'{}')}}catch{return defaults}}
function getSession(){try{let id=sessionStorage.getItem('puffpa-session');if(!id){id=crypto.randomUUID();sessionStorage.setItem('puffpa-session',id)}return id}catch{return 'default'}}
export default function App(){
 const [state,setState]=useState<State|null>(null),[config,setConfig]=useState<Config>(storedConfig),[settings,setSettings]=useState(false),[mode,setMode]=useState<Mode>('self'),[strategy,setStrategy]=useState(false),[messages,setMessages]=useState<Message[]>([]),[input,setInput]=useState(''),[busy,setBusy]=useState(false),[notice,setNotice]=useState(''),[highlight,setHighlight]=useState(false),[dismissed,setDismissed]=useState<string[]>([]),[trigger,setTrigger]=useState<Trigger|null>(null),[alternatives,setAlternatives]=useState(true),[sessionId]=useState(getSession);
 const response=[...messages].reverse().find(m=>m.response)?.response||null;
 const showRight=Boolean(response||strategy);
 useEffect(()=>{Object.entries(brand.colors).forEach(([key,value])=>document.documentElement.style.setProperty('--brand-'+key,value));document.documentElement.style.setProperty('--accent',brand.colors.accent);document.title=brand.fullName+' — 个人美妆与礼赠买手';api<State>('/state').then(s=>{setState(s);if(!localStorage.getItem('glowpa-config'))setConfig({...defaults,...s.llm_defaults})}).catch(e=>setNotice(e.message))},[]);
 useEffect(()=>{if(!highlight)return;const timer=setTimeout(()=>setHighlight(false),3500);return()=>clearTimeout(timer)},[highlight]);
 async function refresh(){const fresh=await api<State>('/state');setState(fresh);return fresh}
 async function save(memory:UserMemory){try{await api<UserMemory>('/memory',memory,'PUT');await refresh();setNotice('已保存到你的个人记忆')}catch(e){setNotice((e as Error).message)}}
 async function send(text=input,currentMode=mode,currentTrigger:Trigger|null=null){
  if(busy||!text.trim())return;
  setBusy(true);setInput('');setNotice('');setTrigger(currentTrigger);setAlternatives(!currentTrigger);
  setMessages(m=>[...m,{role:'user',text}]);
  try{
   const r=await api<AgentTurnResponse>('/chat',{message:text,mode:currentMode,config,trigger_type:currentTrigger?.id,session_id:sessionId});
   setMessages(m=>[...m,{role:'assistant',text:r.reply_markdown,response:r,trigger:currentTrigger}]);
   await refresh();setHighlight(!!r.memory_updates.length);
  }catch(e){setMessages(m=>[...m,{role:'assistant',text:(e as Error).message,error:true}])}finally{setBusy(false)}
 }
 async function stopFeed(){try{const signals=await api<FeedSignals>('/feed/event',{action:'declined'});setState(s=>s?{...s,feed_signals:signals}:s);setNotice('这轮先不买，已停止同类重复推荐')}catch(e){setNotice((e as Error).message)}}
 async function mute(id:string){try{const memory=await api<UserMemory>('/triggers/mute',{trigger_type:id});setState(s=>s?{...s,memory}:s);setTrigger(null);setNotice('已关闭这类提醒，可在重置演示记忆后恢复')}catch(e){setNotice((e as Error).message)}}
 function dismiss(id:string){setDismissed(d=>[...d,id]);setTrigger(null);void stopFeed()}
 function openTrigger(t:Trigger){const next=t.id==='birthday'?'gift:mom':t.id==='membership'?'self':mode;if(next!==mode)setMessages([]);setMode(next);void send(t.message,next,t)}
 async function add(p:ProductSKU){
  if(!state)return;
  const targetId=mode==='self'?null:mode.split(':')[1];
  const nextItem:VanityItem={sku_id:p.id,name:p.name,domain:p.domain,slot:p.slot,routine_time:p.slot==='sunscreen'?'AM':'AM_PM',key_actives:p.key_actives,added_at:new Date().toISOString(),days_used:0,status:'active'};
  if(targetId){
   const gp=state.memory.gift_profiles.find(x=>x.id===targetId);
   if(!gp)return;
   const list=gp.vanity_items||[];
   if(list.some(v=>v.sku_id===p.id)){setNotice('这款单品已在她的梳妆台');return}
   await save({...state.memory,gift_profiles:state.memory.gift_profiles.map(x=>x.id===targetId?{...x,vanity_items:[...list,nextItem]}:x)});
   return;
  }
  if(state.memory.vanity_items.some(v=>v.sku_id===p.id)){setNotice('这款单品已在梳妆台');return}
  await save({...state.memory,vanity_items:[...state.memory.vanity_items,nextItem]});
 }
 function feedback(v:VanityItem,good:boolean){setMode('self');void send(`模拟收货3天反馈：${v.name}（编号 ${v.sku_id}），${good?'很服帖，想记入红榜':'有点不舒服：护肤闷痘/底妆搓泥/香水晕香，请按产品类别先教我补救并记入黑榜'}。`,'self')}
 if(!state)return <div className="loading"><img className="puff-avatar" src={brand.avatars.scarf} alt=""/><h1>{brand.fullName}</h1><p>{notice||'正在整理你的梳妆台…'}</p><button onClick={()=>location.reload()}>重新连接</button></div>;
 return <MotionConfig reducedMotion="user">
  <HeaderBar mode={mode} setMode={m=>{setMode(m);setMessages([]);setTrigger(null);setAlternatives(true)}} strategy={strategy} setStrategy={setStrategy} onSettings={()=>setSettings(true)} busy={busy}/>
  <div className="page-intro"><div><span className="eyebrow">你的贴心专属买手</span><AnimatePresence mode="wait"><motion.h2 key={mode} initial={{opacity:0,y:4}} animate={{opacity:1,y:0}} exit={{opacity:0,y:-4}} transition={{duration:.2}}>{mode==='self'?'照顾好自己，从每一次选择开始。':mode==='gift:mom'?'给妈妈的心意，值得认真一点。':'懂她的喜欢，也懂你的心意。'}</motion.h2></AnimatePresence></div><span className="today">护肤 · 彩妆 · 香氛 <span>✧</span></span></div>
  <ProactiveBar triggers={state.scenarios.triggers.filter(t=>!dismissed.includes(t.id)&&!state.memory.muted_trigger_types.includes(t.id))} onOpen={openTrigger} onDismiss={dismiss} onMute={mute} busy={busy}/>
  <div className="mobile-tabs"><a href="#memory">个人记忆</a><a href="#chat">对话工作台</a>{showRight&&<a href="#decision">决策参考</a>}</div>
  <div className={'app-grid'+(showRight?' with-right':'')}>
   <div id="memory"><SidebarMemory mode={mode} memory={state.memory} catalog={state.catalog} save={save} feedback={feedback} highlight={highlight} busy={busy} reset={async()=>{try{await api<UserMemory>('/memory/reset',{});await refresh();setMessages([]);setDismissed([]);setNotice('演示记忆已重置')}catch(e){setNotice((e as Error).message)}}}/></div>
   <div id="chat"><ChatWorkspace messages={messages} input={input} setInput={setInput} send={()=>void send()} busy={busy} examples={state.scenarios.examples} exampleLabels={state.scenarios.example_labels} trigger={trigger} onDismiss={()=>trigger&&dismiss(trigger.id)} onMute={()=>trigger&&void mute(trigger.id)} onAlternatives={()=>{setAlternatives(true);document.getElementById('decision')?.scrollIntoView({behavior:'smooth',block:'nearest'})}}/></div>
   <AnimatePresence>{showRight&&<motion.div id="decision" key={strategy?'strategy':'decision'} initial={{opacity:0,x:28,scale:.985}} animate={{opacity:1,x:0,scale:1}} exit={{opacity:0,x:20,scale:.985}} transition={{type:'spring',stiffness:270,damping:27}}>{strategy?<StrategyDrawer response={response} feedSignals={state.feed_signals}/>:<DecisionPanel response={response} add={add} busy={busy} showAlternatives={alternatives} feedSignals={state.feed_signals} onDecline={()=>void stopFeed()}/>}</motion.div>}</AnimatePresence>
  </div>
  <footer><span>{brand.fullName}</span><span>{state.data_notice}</span><span>愿每一次选择，都更安心从容。</span></footer>
  <AnimatePresence>{notice&&<motion.div key="toast" role="status" className="toast" initial={{opacity:0,y:10}} animate={{opacity:1,y:0}} exit={{opacity:0,y:8}} transition={{duration:.2}} onClick={()=>setNotice('')}>{notice} <span>×</span></motion.div>}</AnimatePresence>
  {strategy&&!config.api_key&&!state.llm_configured&&<button className="connection-notice" onClick={()=>setSettings(true)}><span className="live-dot"/> 配置后台模型连接 ↗</button>}
  {settings&&<SettingsModal config={config} onClose={()=>setSettings(false)} onSave={(c,remember)=>{setConfig(c);if(remember)localStorage.setItem('glowpa-config',JSON.stringify(c));else localStorage.removeItem('glowpa-config');setSettings(false);setNotice('模型配置已保存')}}/>}
 </MotionConfig>;
}