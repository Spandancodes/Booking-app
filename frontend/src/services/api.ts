// BroadcastChannel excludes the sending object, not other objects in the same tab.
// Share the provider's channel so a successful login cannot reload its own page.
let accountChannel: BroadcastChannel | undefined;
function accountChanges() {
  if (typeof window === "undefined" || typeof BroadcastChannel !== "function") return;
  return accountChannel ??= new BroadcastChannel("campus-account-change");
}
export function onExternalAccountChange(reset: () => void) {
  const channel = accountChanges();
  channel?.addEventListener("message", reset);
  return () => {
    channel?.removeEventListener("message", reset);
    channel?.close();
    if (accountChannel === channel) accountChannel = undefined;
  };
}

let refreshing: Promise<void> | null = null;
function csrf(){return document.cookie.split('; ').find(v=>v.startsWith('csrf_token='))?.slice(11)||'';}
export class ApiError extends Error {constructor(public status:number,message:string){super(message);}}

async function refreshOnce(observedCsrf:string){
 const rotate=async()=>{
  // Another request or tab may already have replaced this session's cookies.
  if(csrf()!==observedCsrf)return;
  await api('/auth/refresh','POST',undefined,false);
 };
 if(typeof navigator!=='undefined'&&navigator.locks){
  await navigator.locks.request('campus-session-refresh',rotate);
 }else await rotate();
}

export async function api<T=Record<string,unknown>>(path:string,method='GET',body?:unknown,retry=true):Promise<T>{
 const observedCsrf=csrf();
 const response=await fetch('/api/v1'+path,{method,credentials:'same-origin',headers:{...(body instanceof FormData ? {} : {'Content-Type':'application/json'}),'X-CSRF-Token':observedCsrf},body:body===undefined?undefined:body instanceof FormData?body:JSON.stringify(body)});
 if(response.status===401&&retry&&!path.startsWith('/auth/')){
  refreshing??=refreshOnce(observedCsrf).finally(()=>{refreshing=null;});
  await refreshing;
  return api<T>(path,method,body,false);
 }
 // Proxy failures can be HTML. Do not display a raw response body to the user.
 const data=await response.json().catch(()=>null);
 if(!response.ok)throw new ApiError(response.status,data?.error?.message||'Request failed. Please try again.');
 if(data===null)throw new ApiError(502,'Invalid server response. Please try again.');
 if(method==='POST'&&['/auth/login','/auth/logout','/users/me/change-password','/users/me/deactivate'].includes(path)){
  accountChanges()?.postMessage('changed');
 }
 return data as T;
}
