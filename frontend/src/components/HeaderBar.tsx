import {brand} from '../config/brand';
import {Settings2,ScanLine} from 'lucide-react';
import {AnimatePresence,motion} from 'motion/react';
import {isStaticDemoMode} from '../api/client';
import type {Mode} from '../types/agent';
export function HeaderBar({mode,setMode,strategy,setStrategy,onSettings,busy}:{mode:Mode;setMode:(m:Mode)=>void;strategy:boolean;setStrategy:(v:boolean)=>void;onSettings:()=>void;busy:boolean}){
 return <header>
  <a className="brand" href="#top" onClick={e=>{e.preventDefault();window.scrollTo({top:0,behavior:'smooth'})}}><span className="brand-mark"><img className="puff-avatar" src={brand.avatars.magnifier} alt=""/></span><span>{brand.name}<small>{brand.tagline}</small></span></a>
  <nav aria-label="购物场景" className="segmented">{([['self','自用梳妆台'],['gift:mom','送妈妈'],['gift:bestie','送闺蜜']] as const).map(([id,label])=><button disabled={busy} key={id} onClick={()=>setMode(id)} aria-pressed={mode===id}>{mode===id&&<motion.span className="segment-active" layoutId="mode" transition={{type:'spring',bounce:0,duration:.35}}/>}<span>{label}</span></button>)}</nav>
  <div className="header-actions">
   <AnimatePresence>{strategy&&!isStaticDemoMode()&&<motion.button key="api-btn" className="plain" initial={{opacity:0,x:8}} animate={{opacity:1,x:0}} exit={{opacity:0,x:8}} transition={{duration:.18}} onClick={onSettings}><Settings2 size={16}/> 模型设置</motion.button>}</AnimatePresence>
   <button className={'strategy-toggle '+(strategy?'on':'')} role="switch" aria-checked={strategy} onClick={()=>setStrategy(!strategy)}><ScanLine size={16}/>商业策略透视<span className="switch-knob"/></button>
  </div>
 </header>;
}