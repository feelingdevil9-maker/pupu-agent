import {brand} from '../config/brand';
import {useEffect,useRef,useState} from 'react';
import {ArrowUp,ShieldCheck,ArrowUpRight,Leaf} from 'lucide-react';
import {AnimatePresence,motion} from 'motion/react';
import Markdown from 'react-markdown';
import {PupuBuddy} from './PupuBuddy';
import {isStaticDemoMode} from '../api/client';
import type {Message,Trigger} from '../types/agent';

const THINK_STEPS=[
 '扑扑凑近把你的需求看仔细啦，马上翻小本本～',
 '先去你的数字梳妆台抽屉翻一翻，避开红黑榜雷区…',
 '拿着放大镜在 1,500 款档案里按价位层层淘好货 ✨',
 '对比完近一年大促走势和成分脾气，这就端上来～',
];

function ThinkingIndicator(){
 const [step,setStep]=useState(0);
 useEffect(()=>{
  const id=setInterval(()=>setStep(s=>(s+1)%THINK_STEPS.length),2200);
  return()=>clearInterval(id);
 },[]);
 return <motion.div key="thinking" role="status" className="thinking-card" initial={{opacity:0,y:8}} animate={{opacity:1,y:0}} exit={{opacity:0,y:-4}} transition={{duration:.22}}>
  <PupuBuddy variant="thinking" state="busy"/>
  <div className="thinking-copy">
   <AnimatePresence mode="wait">
    <motion.span key={step} initial={{opacity:0,y:4}} animate={{opacity:1,y:0}} exit={{opacity:0,y:-4}} transition={{duration:.2}}>{THINK_STEPS[step]}</motion.span>
   </AnimatePresence>
   <small>扑扑正在悄悄替你把关成分与价盘，别急哟</small>
  </div>
 </motion.div>;
}

function StreamingMarkdown({text,animate,onComplete}:{text:string;animate:boolean;onComplete?:()=>void}){
 const [len,setLen]=useState(animate?0:text.length);
 useEffect(()=>{
  if(!animate){setLen(text.length);onComplete?.();return}
  setLen(0);
  const step=Math.max(3,Math.ceil(text.length/75));
  const id=setInterval(()=>{
   setLen(cur=>{
    const next=Math.min(text.length,cur+step);
    if(next>=text.length){clearInterval(id);onComplete?.()}
    return next;
   });
  },18);
  return()=>clearInterval(id);
 },[text,animate]);
 const done=len>=text.length;
 return <div className="markdown" onClick={()=>{if(!done){setLen(text.length);onComplete?.()}}}>
  <Markdown>{text.slice(0,len)}</Markdown>
  {!done&&<span className="stream-caret" aria-hidden="true"/>}
 </div>;
}

export function ChatWorkspace({messages,input,setInput,send,busy,examples,exampleLabels,trigger,onDismiss,onMute,onAlternatives}:{messages:Message[];input:string;setInput:(s:string)=>void;send:()=>void;busy:boolean;examples:string[];exampleLabels:string[];trigger:Trigger|null;onDismiss:()=>void;onMute:()=>void;onAlternatives:()=>void}){
 const end=useRef<HTMLDivElement>(null);
 const [doneIdx,setDoneIdx]=useState<number>(-1);
 useEffect(()=>{end.current?.scrollIntoView({behavior:'smooth',block:'nearest'})},[messages,busy,doneIdx]);
 return <main className="workspace">
  <div className="workspace-top"><span><span className="live-dot"/> 你的专属买手，随时在这里</span>{isStaticDemoMode()?<span className="static-mode-pill">纯静态演示模式 · 内置真实运行快照</span>:<span>私密专属对话</span>}</div>
  <div className="message-scroll">
   <AnimatePresence mode="wait">{!messages.length&&<motion.div key="welcome" className="welcome" initial={{opacity:0,y:10}} animate={{opacity:1,y:0}} exit={{opacity:0,y:-6}} transition={{duration:.28,ease:[.22,1,.36,1]}}>
    <div className="welcome-symbol"><img className="puff-avatar" src={brand.avatars.scarf} alt={brand.name}/></div>
    <span className="eyebrow">恰到好处的温柔提醒</span>
    <h1>每一份种草，<br/>都值得<span>多懂你一点。</span></h1>
    <p>懂你手里的瓶瓶罐罐，也懂下一次选择。<br/>把纠结交给{brand.assistantName}，留一点时间给自己。</p>
    <div className="welcome-features"><span><ShieldCheck size={15}/>先看适不适合</span><span><Leaf size={15}/>再想需不需要</span></div>
    <div className="starter">
     <span className="eyebrow">从一件小事开始</span>
     <motion.button whileHover={{x:2}} whileTap={{scale:.99}} onClick={()=>setInput(examples[0])}><span>刚刷到的爆款，真的适合我吗？<small>贴一段种草文案，一起看看真实的优缺点</small></span><ArrowUpRight size={18}/></motion.button>
     <motion.button whileHover={{x:2}} whileTap={{scale:.99}} onClick={()=>setInput(examples[1])}><span>想补一瓶，和手头的好好搭配<small>结合已有单品，找到恰好的那一件</small></span><ArrowUpRight size={18}/></motion.button>
    </div>
   </motion.div>}</AnimatePresence>

   <AnimatePresence initial={false}>{messages.map((m,i)=>{
    const isLatestAssistant=m.role==='assistant'&&i===messages.length-1&&!m.error;
    const streamReady=m.role==='user'||m.error||!isLatestAssistant||doneIdx>=i;
    return <motion.article key={i+'-'+m.role} initial={{opacity:0,y:12}} animate={{opacity:1,y:0}} transition={{duration:.28,ease:[.22,1,.36,1]}} className={'message '+m.role+(m.error?' error':'')}>
     <span className="message-label">{m.role==='assistant'?<><img className="msg-pupu" src={brand.avatars.note} alt=""/> {brand.assistantName}</>:'你'}</span>
     {m.response?.zero_cost_advice&&<motion.div className="zero-cost" initial={{opacity:0,scale:.98}} animate={{opacity:1,scale:1}} transition={{duration:.24}}><span className="eyebrow"><Leaf size={13}/>先用好手里的 · 零消费解法</span><p>{m.response.zero_cost_advice}</p>{trigger&&<><small>{trigger.basis}</small><div className="actions"><button onClick={onAlternatives}>看看无冲突备选</button><button onClick={onDismiss}>这次不用了</button><button onClick={onMute}>以后别提醒这类</button></div></>}</motion.div>}
     {m.response?.strategy_telemetry.eval_metrics.degraded_fallback_used&&<div className="degraded-banner">当前由本地规则先行把关，为你整理客观参考结论。</div>}
     {m.role==='assistant'&&!m.error?<StreamingMarkdown text={m.text} animate={isLatestAssistant} onComplete={()=>setDoneIdx(prev=>Math.max(prev,i))}/>:<div className="markdown"><Markdown>{m.text}</Markdown></div>}
     {streamReady&&!!m.response?.memory_updates.length&&<div className="memory-notes">{m.response.memory_updates.map((t,idx)=><motion.span key={t} initial={{opacity:0,scale:.92}} animate={{opacity:1,scale:1}} transition={{delay:.05*idx,duration:.22}}>✧ 已记住 · {t}</motion.span>)}</div>}
    </motion.article>;
   })}</AnimatePresence>

   <AnimatePresence>{busy&&<ThinkingIndicator/>}</AnimatePresence>
   <div ref={end}/>
  </div>

  <div className="composer-area">
   <div className="example-chips">{examples.slice(0,6).map((s,i)=><motion.button whileHover={{y:-1}} whileTap={{scale:.97}} disabled={busy} key={s} onClick={()=>setInput(s)}>{exampleLabels[i]||'聊聊这个'} <span>↗</span></motion.button>)}</div>
   <form className="composer" onSubmit={e=>{e.preventDefault();send()}}>
    <PupuBuddy variant="composer" state={busy?'busy':input.trim()?'typing':'idle'}/>
    <textarea aria-label={'向'+brand.assistantName+'提问'} placeholder="贴一段种草文案，或聊聊你的护肤小纠结…" value={input} maxLength={6000} onChange={e=>setInput(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();send()}}}/>
    <div><small>懂搭配 · 说真话 · 记住你</small><button aria-label="发送消息" disabled={busy||!input.trim()} className="send"><ArrowUp size={20}/></button></div>
   </form>
   <p className="composer-note">参考价与适配建议仅作日常选品辅助 · 个体肤质存在差异</p>
  </div>
 </main>;
}