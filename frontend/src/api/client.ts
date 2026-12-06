import {handleStaticApi} from './staticDemo';

declare const __STATIC_DEMO__:boolean|undefined;

let staticDemoActive=Boolean(
 (typeof __STATIC_DEMO__!=='undefined'&&__STATIC_DEMO__)||
 (typeof window!=='undefined'&&window.location.protocol==='file:')
);

export function isStaticDemoMode(){return staticDemoActive}

export async function api<T>(path:string,body?:unknown,method='POST'):Promise<T>{
 if(staticDemoActive){
  return handleStaticApi<T>(path,body);
 }
 try{
  const r=await fetch('/api'+path,{
   method:body===undefined?'GET':method,
   headers:{'Content-Type':'application/json'},
   body:body===undefined?undefined:JSON.stringify(body)
  });
  const ct=r.headers.get('content-type')||'';
  if(!ct.includes('application/json')){
   if(r.status===404||r.status===405){
    staticDemoActive=true;
    return handleStaticApi<T>(path,body);
   }
   throw new Error('服务返回非 JSON 响应');
  }
  const data=await r.json();
  if(!r.ok)throw new Error(typeof data.detail==='string'?data.detail:'请求数据有误，请检查输入');
  return data;
 }catch(e){
  if(path==='/state'||e instanceof TypeError){
   staticDemoActive=true;
   return handleStaticApi<T>(path,body);
  }
  throw e;
 }
}
