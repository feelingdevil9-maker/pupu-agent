import {useEffect,useState} from 'react';
import {AnimatePresence,motion} from 'motion/react';

type BuddyState='idle'|'typing'|'busy';

const POKE_LINES=[
 '贴过来，扑扑帮你挑挑看～',
 '先看适不适合，再想买不买呀 ✨',
 '别冲动下单，让我先翻翻你的梳妆台',
 '有红黑榜踩雷款？我替你拦着！',
];

export function PupuBuddy({state,variant='composer'}:{state:BuddyState;variant?:'composer'|'thinking'}){
 const [poked,setPoked]=useState(false);
 const [tipIdx,setTipIdx]=useState(0);
 const [blinking,setBlinking]=useState(false);

 useEffect(()=>{
  const id=setInterval(()=>{
   setBlinking(true);
   const t=setTimeout(()=>setBlinking(false),170);
   return()=>clearTimeout(t);
  },3400);
  return()=>clearInterval(id);
 },[]);

 function handlePoke(){
  if(variant!=='composer')return;
  setTipIdx(i=>(i+1)%POKE_LINES.length);
  setPoked(true);
 }

 useEffect(()=>{
  if(!poked)return;
  const t=setTimeout(()=>setPoked(false),2400);
  return()=>clearTimeout(t);
 },[poked,tipIdx]);

 const isThinking=state==='busy'||variant==='thinking';
 const isTyping=state==='typing'&&!isThinking;

 const bodyAnim=isThinking
  ?{y:[0,-3,0],rotate:[-6,6,-6]}
  :poked
   ?{y:[0,-8,0,-4,0],scale:[1,1.08,1]}
   :isTyping
    ?{y:[0,-3.5,0],rotate:[-4,-1,-4]}
    :{y:[0,-2.5,0],rotate:[0,1.5,0,-1.5,0]};

 const bodyTransition=isThinking
  ?{duration:1.3,repeat:Infinity,ease:'easeInOut' as const}
  :poked
   ?{duration:.55,ease:'easeOut' as const}
   :isTyping
    ?{duration:.7,repeat:Infinity,ease:'easeInOut' as const}
    :{duration:3.2,repeat:Infinity,ease:'easeInOut' as const};

 const variantClass=variant==='composer'?'pupu-corner':'pupu-thinking';
 return (
  <div className={'pupu-buddy '+variantClass+(isTyping?' is-typing':'')+(isThinking?' is-thinking':'')}>
   <AnimatePresence>
    {variant==='composer'&&(poked||(isTyping&&!poked))&&(
     <motion.div
      key={poked?'poke-'+tipIdx:'typing'}
      className="pupu-speech"
      initial={{opacity:0,y:4,scale:.92}}
      animate={{opacity:1,y:0,scale:1}}
      exit={{opacity:0,y:3,scale:.92}}
      transition={{duration:.18}}
     >
      {poked?POKE_LINES[tipIdx]:'在认真记下来哟…'}
     </motion.div>
    )}
   </AnimatePresence>

   <motion.button
    type="button"
    tabIndex={variant==='composer'?0:-1}
    aria-label={variant==='composer'?'点一点可爱的扑扑':'思考中的扑扑'}
    className="pupu-buddy-btn"
    onClick={handlePoke}
    animate={bodyAnim}
    transition={bodyTransition}
    whileHover={variant==='composer'?{scale:1.08,y:-2}:undefined}
    whileTap={variant==='composer'?{scale:.93}:undefined}
   >
    <svg viewBox="0 0 92 90" className="pupu-buddy-svg" aria-hidden="true">
     <defs>
      <linearGradient id={'pb-'+variant} x1=".4" y1="0" x2=".5" y2="1">
       <stop stopColor="#FFB5C0"/>
       <stop offset=".5" stopColor="#FFF3E6"/>
       <stop offset="1" stopColor="#EED4AF"/>
      </linearGradient>
      <radialGradient id={'pe-'+variant}>
       <stop stopColor="#795046"/>
       <stop offset="1" stopColor="#4D342E"/>
      </radialGradient>
     </defs>
     <ellipse cx="45" cy="82" rx="22" ry="3" fill="#C9B396" opacity=".16"/>
     <path d="M29 73q-1 11 7 10 7 0 7-9m9 0q0 10 7 9 7-1 6-12" fill="#E8C9A4"/>
     <path d="M45 6C41 4 17 30 16 53 13 69 24 78 45 78s31-9 29-25C72 30 50 6 45 6Z" fill={`url(#pb-${variant})`} stroke="#E8C9B8" strokeWidth=".8"/>

     {/* Animated waving little arms */}
     <motion.path
      d="M17 54q-10 2-8 11 5 7 12-4"
      fill="#F1D9B6"
      animate={isTyping?{rotate:[-8,12,-8]}:poked?{rotate:[0,-18,0]}:{rotate:[0,4,0]}}
      style={{transformOrigin:'19px 56px'}}
      transition={{duration:isTyping?.45:2.2,repeat:isTyping||!poked?Infinity:0}}
     />
     <motion.path
      d="M72 52q11 2 9 10-4 6-10-3"
      fill="#F1D9B6"
      animate={isThinking?{rotate:[-10,8,-10]}:isTyping?{rotate:[8,-12,8]}:{rotate:[0,-4,0]}}
      style={{transformOrigin:'71px 55px'}}
      transition={{duration:isTyping?.45:2.2,repeat:Infinity}}
     />

     {/* Cute peach bow */}
     <path d="m24 28-9-6-2 9 10 1 2 9 6-6-6-6" fill="#FFF2E4" stroke="#E9C9B7" strokeWidth=".8"/>
     <circle cx="24" cy="30" r="3" fill="#F2D8C3"/>

     {/* Expressive eyes by state */}
     {poked||isTyping?(
      <>
       <path d="M30 48q4-5 8 0" fill="none" stroke="#5A3D36" strokeWidth="2.5" strokeLinecap="round"/>
       <path d="M53 48q4-5 8 0" fill="none" stroke="#5A3D36" strokeWidth="2.5" strokeLinecap="round"/>
      </>
     ):blinking?(
      <>
       <path d="M30 48h8" stroke="#5A3D36" strokeWidth="2.3" strokeLinecap="round"/>
       <path d="M53 48h8" stroke="#5A3D36" strokeWidth="2.3" strokeLinecap="round"/>
      </>
     ):(
      <>
       <ellipse cx="34" cy="47" rx="4" ry="5" fill={`url(#pe-${variant})`}/>
       <ellipse cx="57" cy="47" rx="4" ry="5" fill={`url(#pe-${variant})`}/>
       <circle cx="33" cy="45.4" r="1.2" fill="white"/>
       <circle cx="56" cy="45.4" r="1.2" fill="white"/>
      </>
     )}

     {/* Mouth & rosy cheeks */}
     <path d={isThinking?'M42 55q3-2 6 0':'M41 54q5 4 9 0'} fill="none" stroke="#80544B" strokeWidth="2.3" strokeLinecap="round"/>
     <ellipse cx="27" cy="55" rx="6" ry="3.8" fill="#EF9F91" opacity={poked?.9:.68}/>
     <ellipse cx="63" cy="55" rx="6" ry="3.8" fill="#EF9F91" opacity={poked?.9:.68}/>

     {/* Thinking magnifier / floating sparkles */}
     {isThinking&&(
      <g>
       <path d="m73 63 5-13" stroke="#D6B56C" strokeWidth="4" strokeLinecap="round"/>
       <circle cx="79" cy="43" r="9.2" fill="#FFF9EEAA" stroke="#D6B56C" strokeWidth="2.8"/>
       <motion.circle cx="67" cy="14" r="2.2" fill="#D6A99F" animate={{opacity:[.2,1,.2],y:[0,-3,0]}} transition={{duration:1,repeat:Infinity,delay:0}}/>
       <motion.circle cx="75" cy="9" r="2.6" fill="#C98F93" animate={{opacity:[.2,1,.2],y:[0,-4,0]}} transition={{duration:1,repeat:Infinity,delay:.25}}/>
       <motion.circle cx="84" cy="13" r="2" fill="#D6B56C" animate={{opacity:[.2,1,.2],y:[0,-3,0]}} transition={{duration:1,repeat:Infinity,delay:.5}}/>
      </g>
     )}
    </svg>
   </motion.button>
  </div>
 );
}
