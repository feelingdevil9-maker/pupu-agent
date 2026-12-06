import {brand,consumerTierLabels} from '../config/brand';
import {useState,type ReactNode} from 'react';
import {Plus,Trash2,SlidersHorizontal,Heart,Gift,RotateCcw,ChevronDown,Sparkles} from 'lucide-react';
import {AnimatePresence,motion} from 'motion/react';
import type {Mode,UserMemory,ProductSKU,GiftProfile,VanityItem} from '../types/agent';

function AccordionSection({title,icon,badge,open,onToggle,action,children}:{title:string;icon?:ReactNode;badge?:string;open:boolean;onToggle:()=>void;action?:ReactNode;children:ReactNode}){
 return (
  <section className={'acc-section'+(open?' is-open':'')}>
   <div className="acc-head">
    <button type="button" className="acc-trigger" aria-expanded={open} onClick={onToggle}>
     <span className="acc-title">{icon}{title}{badge&&<span className="acc-badge">{badge}</span>}</span>
     <motion.span className="acc-chevron" animate={{rotate:open?180:0}} transition={{type:'spring',stiffness:320,damping:26}}>
      <ChevronDown size={15}/>
     </motion.span>
    </button>
    {action}
   </div>
   <AnimatePresence initial={false}>
    {open&&(
     <motion.div
      className="acc-body"
      initial={{height:0,opacity:0}}
      animate={{height:'auto',opacity:1}}
      exit={{height:0,opacity:0}}
      transition={{height:{duration:.28,ease:[.22,1,.36,1]},opacity:{duration:.2}}}
     >
      <div className="acc-inner">{children}</div>
     </motion.div>
    )}
   </AnimatePresence>
  </section>
 );
}

export function SidebarMemory({mode,memory,catalog,save,feedback,highlight,busy,reset}:{mode:Mode;memory:UserMemory;catalog:ProductSKU[];save:(m:UserMemory)=>Promise<void>;feedback:(v:VanityItem,good:boolean)=>void;highlight:boolean;busy:boolean;reset:()=>void}){
 const vanityChoices=[...catalog.filter(p=>!p.category.endsWith('_gift'))].sort((a,b)=>Number(!!b.is_hero_sku)-Number(!!a.is_hero_sku)||Number(/[\u4e00-\u9fa5]/.test(b.name))-Number(/[\u4e00-\u9fa5]/.test(a.name)));
 const [add,setAdd]=useState(false),[edit,setEdit]=useState(false),[gift,setGift]=useState<GiftProfile|null>(null),[draft,setDraft]=useState(memory),[selected,setSelected]=useState('');
 const [openSection,setOpenSection]=useState<{profile:boolean;vanity:boolean;lists:boolean;gifts:boolean}>({profile:false,vanity:false,lists:false,gifts:false});
 const [openFeedback,setOpenFeedback]=useState<string|null>(null);
 const activeSelected=selected||vanityChoices[0]?.id||'';
 const activeTarget=mode==='self'?null:mode.split(':')[1];
 const activeGift=activeTarget?memory.gift_profiles.find(p=>p.id===activeTarget)||null:null;
 const activeEpisodes=activeGift?[]:(memory.active_episodes?.filter(e=>e.status!=='resolved')||[]);
 const editTierOptions:[UserMemory['price_sensitivity_tier'],string][]=[['L1','平价实用（150元以内）'],['L2','功效囤货（150–499元）'],['L3','专柜买赠（500–1500元）'],['L4','奢护体验（1800元以上）']];
 const toggle=(key:keyof typeof openSection)=>setOpenSection(s=>({...s,[key]:!s[key]}));

 const currentVanity=activeGift?(activeGift.vanity_items||[]):memory.vanity_items;
 const currentLikes=activeGift?(activeGift.likes||[]):memory.likes;
 const currentDislikes=activeGift?activeGift.taboos:memory.dislikes;
 const currentTier=activeGift?activeGift.price_sensitivity_tier:memory.price_sensitivity_tier;
 const heroAvatar=mode==='gift:mom'?brand.avatars.scarf:mode==='gift:bestie'?brand.avatars.note:brand.avatars.dropper;
 const heroHeading=activeGift?`${activeGift.label.split('（')[0]}的档案`:'我的肤质档案';
 const heroTitle=activeGift?activeGift.label:memory.skin_type.split('（')[0];
 const heroSub=activeGift?activeGift.skin_or_style:(memory.skin_type.includes('（')?memory.skin_type.split('（')[1].replace('）',''):memory.skin_type);
 const summaryText=activeGift?`礼赠预算 ¥${activeGift.budget_range} · ${activeGift.past_gifts.length} 件历史礼物`:`预算 ¥${memory.budget_ceiling} 以内 · 关注 ${memory.concerns.length} 项`;
 const updateVanity=(next:VanityItem[])=>activeGift
  ?save({...memory,gift_profiles:memory.gift_profiles.map(p=>p.id===activeGift.id?{...p,vanity_items:next}:p)})
  :save({...memory,vanity_items:next});

 return <aside className={'sidebar '+(highlight?'memory-glow':'')}>
  <div className="section-label">{activeGift?`${activeGift.label.split('（')[0]}的专属空间`:'我的私人空间'} <span className="live-dot"/></div>
  <AnimatePresence mode="wait">
   <motion.div key={mode} className="sidebar-mode-body" initial={{opacity:0,y:6}} animate={{opacity:1,y:0}} exit={{opacity:0,y:-4}} transition={{duration:.2}}>
    <section className="profile-hero">
     <div className="section-title"><h3>{heroHeading}</h3><button className="icon-btn" disabled={busy} aria-label="编辑档案" onClick={()=>{if(activeGift){setGift({...activeGift})}else{setDraft(memory);setEdit(!edit)}}}><SlidersHorizontal size={15}/></button></div>
     <div className="profile-avatar"><img className="puff-avatar" src={heroAvatar} alt=""/></div>
     <h2 className="skin-title">{heroTitle}</h2>
     <p className="muted small">{heroSub}</p>
     <div className="tier-badge">{consumerTierLabels[currentTier]}</div>
     <AnimatePresence>{!!activeEpisodes.length&&<motion.div className="tags episode-tags" initial={{opacity:0,height:0}} animate={{opacity:1,height:'auto'}} exit={{opacity:0,height:0}} transition={{duration:.22}}>{activeEpisodes.map(ep=><span className="episode-pill" key={ep.id}><span>⏳ {ep.label}（至{ep.expires_at}）</span><button type="button" className="text-btn inline" disabled={busy} onClick={()=>save({...memory,active_episodes:(memory.active_episodes||[]).map(x=>x.id===ep.id?{...x,status:'resolved'}:x)})}>已恢复</button></span>)}</motion.div>}</AnimatePresence>
     <AnimatePresence>{!activeGift&&!!memory.drift_candidates?.length&&<motion.div className="tags episode-tags" initial={{opacity:0,height:0}} animate={{opacity:1,height:'auto'}} exit={{opacity:0,height:0}}>{memory.drift_candidates.map(dc=><span className="episode-pill" key={dc.dimension+dc.proposed_value}><span>✧ 待确认变化：{dc.proposed_value}</span><button type="button" className="text-btn inline" disabled={busy} onClick={()=>save({...memory,skin_type:dc.dimension==='skin_type'?dc.proposed_value:memory.skin_type,drift_candidates:(memory.drift_candidates||[]).filter(x=>x!==dc)})}>确认更新</button></span>)}</motion.div>}</AnimatePresence>

     <button type="button" className="acc-summary-pill" aria-expanded={openSection.profile} onClick={()=>toggle('profile')}>
      <span><Sparkles size={12}/> {summaryText}</span>
      <motion.span className="acc-chevron" animate={{rotate:openSection.profile?180:0}} transition={{type:'spring',stiffness:320,damping:26}}><ChevronDown size={14}/></motion.span>
     </button>

     <AnimatePresence initial={false}>
      {openSection.profile&&(
       <motion.div className="acc-body" initial={{height:0,opacity:0}} animate={{height:'auto',opacity:1}} exit={{height:0,opacity:0}} transition={{height:{duration:.26,ease:[.22,1,.36,1]},opacity:{duration:.18}}}>
        <div className="acc-inner profile-detail-inner">
         {activeGift?(
          <>
           <div className="tags"><span>{activeGift.age_group}</span><span>{activeGift.brand_expectation}</span></div>
           <div className="profile-facts"><span>礼赠预算 <b>¥{activeGift.budget_range}</b></span><span>已送记录 <b>{activeGift.past_gifts.length} <small>次</small></b></span></div>
          </>
         ):(
          <>
           <div className="tags">{memory.concerns.map(t=><span key={t}>{t}</span>)}</div>
           <div className="profile-facts"><span>日常预算 <b>¥{memory.budget_ceiling} <small>以内</small></b></span><span>优质新锐 <b>{{high:'乐于尝试',medium:'谨慎接受',low:'偏爱大牌'}[memory.white_label_tolerance]}</b></span></div>
          </>
         )}
        </div>
       </motion.div>
      )}
     </AnimatePresence>

     <AnimatePresence>
      {!activeGift&&edit&&(
       <motion.form className="inline-form" initial={{height:0,opacity:0}} animate={{height:'auto',opacity:1}} exit={{height:0,opacity:0}} transition={{duration:.24}} onSubmit={async e=>{e.preventDefault();await save(draft);setEdit(false)}}>
        <label>肤质<input value={draft.skin_type} onChange={e=>setDraft({...draft,skin_type:e.target.value})}/></label>
        <label>价位习惯<select aria-label="价位习惯" value={draft.price_sensitivity_tier} onChange={e=>{const tier=e.target.value as UserMemory['price_sensitivity_tier'];setDraft({...draft,price_sensitivity_tier:tier,budget_ceiling:{L1:149,L2:350,L3:1500,L4:4000}[tier]})}}>{editTierOptions.map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>
        <label>常购品牌（逗号分隔）<input value={draft.favorite_brands.join(',')} onChange={e=>setDraft({...draft,favorite_brands:e.target.value.split(/[,，]/).filter(Boolean)})}/></label>
        <label>预算<input type="number" min="1" max="100000" required value={draft.budget_ceiling} onChange={e=>setDraft({...draft,budget_ceiling:+e.target.value})}/></label>
        <label>新锐接受度<select value={draft.white_label_tolerance} onChange={e=>setDraft({...draft,white_label_tolerance:e.target.value as UserMemory['white_label_tolerance']})}><option value="low">低</option><option value="medium">中</option><option value="high">高</option></select></label>
        <label>红榜（逗号分隔）<input value={draft.likes.join(',')} onChange={e=>setDraft({...draft,likes:e.target.value.split(/[,，]/).filter(Boolean)})}/></label>
        <label>黑榜（逗号分隔）<input value={draft.dislikes.join(',')} onChange={e=>setDraft({...draft,dislikes:e.target.value.split(/[,，]/).filter(Boolean)})}/></label>
        <button disabled={busy} className="primary">保存档案</button>
       </motion.form>
      )}
     </AnimatePresence>
    </section>

    <AccordionSection
     title={activeGift?`${activeGift.label.split('（')[0]}的梳妆台`:'数字梳妆台'}
     badge={`${currentVanity.length.toString().padStart(2,'0')} 件在用`}
     open={openSection.vanity}
     onToggle={()=>toggle('vanity')}
     action={<button type="button" className="icon-btn" aria-label="添加单品" onClick={e=>{e.stopPropagation();setOpenSection(s=>({...s,vanity:true}));setAdd(a=>!a)}}><Plus size={16}/></button>}
    >
     <AnimatePresence initial={false}>{currentVanity.map((v,i)=>{
      const itemKey=(activeGift?.id||'self')+'-'+(v.sku_id||v.name);
      const fbOpen=openFeedback===itemKey;
      return <motion.div layout className="vanity-item" key={itemKey} initial={{opacity:0,y:6}} animate={{opacity:1,y:0}} exit={{opacity:0,x:-10}} transition={{duration:.22}}>
       <div className={'bottle bottle-'+i%4}><i/></div>
       <div className="vanity-info">
        <b>{v.name}</b>
        <small>{{skincare:'护肤',makeup:'彩妆',fragrance:'香氛'}[v.domain]} · {v.routine_time.replace('AM_PM','早 / 晚').replace('AM','早间').replace('PM','晚间')} · {v.status==='paused'?'已暂停':`已用 ${v.days_used} 天`}</small>
        {!activeGift&&<>
         <button type="button" className="vanity-fb-toggle" onClick={()=>setOpenFeedback(fbOpen?null:itemKey)}>3天后体验反馈 ↗</button>
         <AnimatePresence initial={false}>
          {fbOpen&&(
           <motion.div className="feedback-actions" initial={{height:0,opacity:0}} animate={{height:'auto',opacity:1}} exit={{height:0,opacity:0}} transition={{duration:.2}}>
            <button disabled={busy} onClick={()=>feedback(v,true)}>很服帖，存红榜</button>
            <button disabled={busy} onClick={()=>feedback(v,false)}>有点闷痘 / 搓泥</button>
           </motion.div>
          )}
         </AnimatePresence>
        </>}
       </div>
       <button disabled={busy} className="icon-btn remove" aria-label={'移除'+v.name} onClick={()=>void updateVanity(currentVanity.filter(x=>x!==v))}><Trash2 size={12}/></button>
      </motion.div>;
     })}</AnimatePresence>
     <AnimatePresence>
      {add&&(
       <motion.form className="inline-form" initial={{height:0,opacity:0}} animate={{height:'auto',opacity:1}} exit={{height:0,opacity:0}} transition={{duration:.22}} onSubmit={async e=>{e.preventDefault();const p=vanityChoices.find(p=>p.id===activeSelected)!;if(!p||currentVanity.some(v=>v.sku_id===p.id))return;await updateVanity([...currentVanity,{sku_id:p.id,name:p.name,domain:p.domain,slot:p.slot,routine_time:p.slot==='sunscreen'?'AM':'AM_PM',key_actives:p.key_actives,added_at:new Date().toISOString(),days_used:0,status:'active'}]);setAdd(false)}}>
        <label>选择已有单品<select value={activeSelected} onChange={e=>setSelected(e.target.value)}>{vanityChoices.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <button disabled={busy} className="primary">加入梳妆台</button>
       </motion.form>
      )}
     </AnimatePresence>
    </AccordionSection>

    <AccordionSection
     title={activeGift?'她的偏好与禁忌':'我的买手红黑榜'}
     icon={<Heart size={14}/>}
     badge={`喜欢 ${currentLikes.length} · 避开 ${currentDislikes.length}`}
     open={openSection.lists}
     onToggle={()=>toggle('lists')}
    >
     <p className="list-label">{activeGift?'她偏爱的风格与成分':'喜欢，记下来'}</p>
     <div className="tags likes">{currentLikes.map(t=><span key={t}>{t}</span>)}</div>
     <p className="list-label">{activeGift?'送礼需要绕开的雷区':'这些，帮我绕开'}</p>
     <div className="tags dislikes">{currentDislikes.map(t=><span key={t}>{t}</span>)}</div>
    </AccordionSection>

    <AccordionSection
     title="礼赠小档案"
     icon={<Gift size={14}/>}
     badge={`${memory.gift_profiles.length} 位对象`}
     open={openSection.gifts||Boolean(gift)}
     onToggle={()=>toggle('gifts')}
    >
     {memory.gift_profiles.map(p=><button className="gift-profile" key={p.id} onClick={()=>setGift({...p})}><span>{p.id==='mom'?'妈':'友'}</span><div><b>{p.label}</b><small>{p.skin_or_style}</small></div><span>↗</span></button>)}
     <button className="text-btn" onClick={()=>setGift({id:'recipient-'+Date.now(),label:'新的收礼人',age_group:'',skin_or_style:'',brand_expectation:'',likes:[],taboos:[],past_gifts:[],budget_range:'200–400',price_sensitivity_tier:'L2',vanity_items:[]})}>＋ 新增礼赠档案</button>
     <AnimatePresence>
      {gift&&(
       <motion.form className="inline-form" initial={{height:0,opacity:0}} animate={{height:'auto',opacity:1}} exit={{height:0,opacity:0}} transition={{duration:.22}} onSubmit={async e=>{e.preventDefault();await save({...memory,gift_profiles:[...memory.gift_profiles.filter(p=>p.id!==gift.id),gift]});setGift(null)}}>
        {(['label','age_group','skin_or_style','brand_expectation','budget_range'] as const).map(k=><label key={k}>{{label:'称呼',age_group:'年龄',skin_or_style:'肤质 / 风格',brand_expectation:'品牌偏好',budget_range:'预算范围'}[k]}<input value={gift[k]} onChange={e=>setGift({...gift,[k]:e.target.value})}/></label>)}
        <label>礼赠档位偏好<select aria-label="礼赠档位偏好" value={gift.price_sensitivity_tier} onChange={e=>setGift({...gift,price_sensitivity_tier:e.target.value as GiftProfile['price_sensitivity_tier']})}>{editTierOptions.map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>
        <label>偏爱标签（逗号分隔）<input value={(gift.likes||[]).join(',')} onChange={e=>setGift({...gift,likes:e.target.value.split(/[,，]/).filter(Boolean)})}/></label>
        <label>禁忌（逗号分隔）<input value={gift.taboos.join(',')} onChange={e=>setGift({...gift,taboos:e.target.value.split(/[,，]/).filter(Boolean)})}/></label>
        <label>历史礼物（逗号分隔）<input value={gift.past_gifts.join(',')} onChange={e=>setGift({...gift,past_gifts:e.target.value.split(/[,，]/).filter(Boolean)})}/></label>
        <button disabled={busy} className="primary">保存</button>
        <button type="button" onClick={()=>setGift(null)}>取消</button>
       </motion.form>
      )}
     </AnimatePresence>
    </AccordionSection>
   </motion.div>
  </AnimatePresence>

  <button className="text-btn reset" disabled={busy} onClick={reset}><RotateCcw size={13}/>重置演示记忆</button>
 </aside>;
}
