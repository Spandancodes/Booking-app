let refreshing: Promise<void> | null = null;
function csrf(){return document.cookie.split('; ').find(v=>v.startsWith('csrf_token='))?.slice(11)||'';}
export class ApiError extends Error {constructor(public status:number,message:string){super(message);}}
export async function api<T=Record<string,unknown>>(path:string,method='GET',body?:unknown,retry=true):Promise<T>{
 const response=await fetch('/api/v1'+path,{method,credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf()},body:body===undefined?undefined:JSON.stringify(body)});
 if(response.status===401&&retry&&!path.startsWith('/auth/')){
  refreshing??=api('/auth/refresh','POST',undefined,false).then(()=>{}).finally(()=>{refreshing=null;});
  await refreshing;return api<T>(path,method,body,false);
 }
 const data=await response.json();
 if(!response.ok)throw new ApiError(response.status,data.error?.message||'Request failed');
 return data as T;
}
