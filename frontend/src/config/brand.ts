// Final naming, palette and multi-pose Pupu avatars live here; keep the rest of the UI brand-agnostic.
const colors={cream:'#FFF3E6',peach:'#FFB5C0',blush:'#EF9F91',gold:'#D6B56C',accent:'#9B666A',ground:'#F6F3EF'};

type Pose='magnifier'|'dropper'|'scarf'|'note';

function buildPupuSvg(pose:Pose){
 const body=`<defs><linearGradient id="p" x1=".4" y1="0" x2=".5" y2="1"><stop stop-color="${colors.peach}"/><stop offset=".5" stop-color="${colors.cream}"/><stop offset="1" stop-color="#EED4AF"/></linearGradient><radialGradient id="e"><stop stop-color="#795046"/><stop offset="1" stop-color="#4D342E"/></radialGradient></defs><ellipse cx="45" cy="82" rx="24" ry="3" fill="#C9B396" opacity=".15"/><path d="M29 73q-1 11 7 10 7 0 7-9m9 0q0 10 7 9 7-1 6-12" fill="#E8C9A4"/><path d="M45 6C41 4 17 30 16 53 13 69 24 78 45 78s31-9 29-25C72 30 50 6 45 6Z" fill="url(#p)" stroke="#E8C9B8" stroke-width=".6"/><path d="M17 54q-10 4-8 13 5 7 12-6m51-7q11 3 9 11-4 6-10-4" fill="#F1D9B6"/>`;
 const cheeks=`<ellipse cx="27" cy="55" rx="6" ry="3.8" fill="${colors.blush}" opacity=".68"/><ellipse cx="63" cy="55" rx="6" ry="3.8" fill="${colors.blush}" opacity=".68"/>`;
 const bow=`<path d="m24 28-9-6-2 9 10 1 2 9 6-6-6-6" fill="#FFF2E4" stroke="#E9C9B7" stroke-width=".8"/><circle cx="24" cy="30" r="3" fill="#F2D8C3"/>`;
 const eyesNormal=`<ellipse cx="34" cy="47" rx="4" ry="5" fill="url(#e)"/><ellipse cx="57" cy="47" rx="4" ry="5" fill="url(#e)"/><circle cx="33" cy="45.4" r="1.2" fill="white"/><circle cx="56" cy="45.4" r="1.2" fill="white"/><path d="M41 54q5 4 9 0" fill="none" stroke="#80544B" stroke-width="2.3" stroke-linecap="round"/>`;
 const eyesWink=`<ellipse cx="34" cy="47" rx="4" ry="5" fill="url(#e)"/><circle cx="33" cy="45.4" r="1.2" fill="white"/><path d="M61 44l-7 3 7 3" fill="none" stroke="#5A3D36" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/><path d="M42 54q4 3.5 8 0" fill="none" stroke="#80544B" stroke-width="2.3" stroke-linecap="round"/>`;
 const prop={
  magnifier:`${bow}${eyesNormal}${cheeks}<path d="m73 63 5-13" stroke="${colors.gold}" stroke-width="4" stroke-linecap="round"/><circle cx="79" cy="43" r="9.7" fill="#FFF9EEAA" stroke="${colors.gold}" stroke-width="3"/><path d="m75 40 4-2" stroke="white" stroke-width="2" stroke-linecap="round"/>`,
  dropper:`${eyesWink}${cheeks}<rect x="11" y="34" width="6" height="10" rx="3" fill="#F7A7B8" stroke="#E08B9E" stroke-width=".8"/><rect x="8" y="42" width="12" height="3.5" rx="1.6" fill="#FFF8EE" stroke="#E4CBB8" stroke-width=".8"/><path d="M12 45.5h4l-.8 12c-.1 1-2.3 1-2.4 0Z" fill="#FFF6ECDD" stroke="#E2C4B0" stroke-width=".8"/><path d="M12.6 52h2.8l-.4 5.2c-.1.7-1.9.7-2 0Z" fill="#FFB5C0"/>`,
  scarf:`${eyesNormal}${cheeks}<path d="M17 57c14 8 42 8 56 0 2 3 2 7-1 10-14 7-40 7-54 0-3-3-3-7-1-10Z" fill="#F5C9BD" stroke="#E4AEA0" stroke-width=".9"/><path d="M51 62h10l-1 17-5-3-4 3Z" fill="#F5C9BD" stroke="#E4AEA0" stroke-width=".9"/><path d="M24 61q21 6 42 0" fill="none" stroke="#E6B2A4" stroke-width=".8" stroke-dasharray="2 2"/>`,
  note:`${bow}${eyesNormal}${cheeks}<rect x="65" y="46" width="16" height="20" rx="3.5" fill="#FFFBF4" stroke="#DEC8B4" stroke-width="1.2"/><path d="M69 52h8M69 56h8M69 60h5" stroke="#B68B8E" stroke-width="1.4" stroke-linecap="round"/><path d="M13 24l1.5 3.5 3.5 1.5-3.5 1.5-1.5 3.5-1.5-3.5-3.5-1.5 3.5-1.5Z" fill="#F3C1C8"/>`,
 }[pose];
 return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 92 90">${body}${prop}</svg>`)}`;
}

const avatars={
 magnifier:buildPupuSvg('magnifier'),
 dropper:buildPupuSvg('dropper'),
 scarf:buildPupuSvg('scarf'),
 note:buildPupuSvg('note'),
};

export const brand={name:'扑扑',englishName:'',assistantName:'扑扑',fullName:'扑扑',tagline:'私人美妆与礼赠买手',colors,avatar:avatars.magnifier,avatars,designReference:'/assets/pupu_design_v1.jpg',welcomeHeading:'每一份心动，都值得多懂你一点。'};
export const tierLabels={L1:'平价质价比',L2:'大众功效派',L3:'专柜机制派',L4:'顶奢尊享派'};
export const consumerTierLabels={L1:'偏好平价实用路线',L2:'偏好功效与性价比',L3:'偏好专柜与买赠机制',L4:'偏好顶奢与专柜体验'};
