import {useState} from 'react';
import {BadgeCheck,Ticket,Package} from 'lucide-react';
import {motion} from 'motion/react';
import type {PriceInsight} from '../types/agent';
export function PriceInsightCard({card}:{card:PriceInsight}){
 const [hovered,setHovered]=useState<number|null>(null);
 const values=card.price_history_1y||[];
 const min=Math.min(...values),max=Math.max(...values);
 const range=Math.max(max-min,1);
 const coords=values.map((v,i)=>({x:10+i*260/11,y:64-(v-min)/range*48,v,m:i+1}));
 const points=coords.map(c=>`${c.x},${c.y}`).join(' ');
 const active=hovered!==null?coords[hovered]:null;
 const cur=card.current_price||0;
 const ratio=active&&cur?((active.v/cur)*10).toFixed(1):null;
 const tag=active?.m===11?' · 双11':active?.m===6?' · 618':active?.m===3?' · 3.8节':'';
 const badgeLabel=card.mode==='privilege'?'品牌尊享权益':card.mode==='bundle'?'专柜买赠参考':'近一年价格参考';
 return <motion.section className={'price-insight '+card.mode} initial={{opacity:0,y:8}} animate={{opacity:1,y:0}} transition={{duration:.3,ease:[.22,1,.36,1]}}>
  <div className="section-title"><span className="eyebrow">{badgeLabel}</span>{card.mode==='privilege'?<BadgeCheck size={17}/>:card.mode==='bundle'?<Package size={17}/>:<Ticket size={17}/>}</div>
  <h3>{card.product_name}</h3>
  {card.hero_tier_strategy&&<p className="hero-strategy">{card.hero_tier_strategy}</p>}
  {card.show_price_history&&!!values.length&&<>
   <div className="price-history" aria-label="近一年模拟价格走势">
    <div className="price-hover-pill">{active?<span>{active.m}月{tag} · 参考 <b>¥{active.v}</b>{ratio?`（约 ${ratio} 折）`:''}</span>:<span>悬停圆点查看各月大促参考价</span>}</div>
    <svg viewBox="0 0 280 80" role="img" aria-label="12个月模拟价格趋势" onMouseLeave={()=>setHovered(null)}>
     <line x1="10" x2="270" y1="68" y2="68" stroke="#e6dccf"/>
     <motion.polyline key={card.product_id+values.join(',')} points={points} fill="none" stroke="#a77976" strokeWidth="2" strokeLinejoin="round" initial={{pathLength:0,opacity:.4}} animate={{pathLength:1,opacity:1}} transition={{duration:.75,ease:[.22,1,.36,1]}}/>
     {coords.map((c,i)=><g key={i} onMouseEnter={()=>setHovered(i)} onClick={()=>setHovered(i)} style={{cursor:'pointer'}}>
      <circle cx={c.x} cy={c.y} r="9" fill="transparent"/>
      <circle cx={c.x} cy={c.y} r={hovered===i?4.2:2.2} fill={hovered===i?'#8d5256':'#a77976'}><title>{c.m}月 · 模拟¥{c.v}</title></circle>
     </g>)}
    </svg>
    <div><small>1月</small><small>3.8</small><small>618</small><small>双11</small><small>12月</small></div>
   </div>
   <div className="price-stats"><span>当前参考<b>¥{card.current_price}</b></span><span>模拟均价<b>¥{card.avg_1y_price}</b></span><span>模拟低价<b>¥{card.low_1y_price}</b></span></div>
   {card.available_coupons?.map(c=><p className="coupon-note" key={c}><Ticket size={12}/>{c}</p>)}
   <small>{card.promo_window_hint}</small>
  </>}
  {card.mode==='bundle'&&<div className="benefit-note"><span className="eyebrow">看清买赠的总容量</span><p>{card.unit_price_note}</p></div>}
  {card.membership_perk&&<div className="membership-note"><span className="eyebrow">{card.mode==='privilege'?'官旗尊享体验':'站内官方套组'}</span><h4>{card.membership_perk.title}</h4><p>{card.membership_perk.ad_value_note}</p><span className="demo-tag">权益展示样本 · 尚不可领取核销</span></div>}
  <p className="data-note">{card.data_notice}</p>
 </motion.section>;
}