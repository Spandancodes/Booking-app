import {afterEach,it,expect,vi} from 'vitest';
import {api, onExternalAccountChange} from './api';
afterEach(()=>vi.restoreAllMocks());
it('coordinates concurrent expired requests into one refresh',async()=>{
 document.cookie='csrf_token=old; path=/';
 let rotations=0;
 const requests=new Map<string,number>();
 vi.spyOn(globalThis,'fetch').mockImplementation(async(input)=>{
  const path=String(input);
  if(path.endsWith('/auth/refresh')){
   rotations++;
   await new Promise(resolve=>setTimeout(resolve,10));
   document.cookie='csrf_token=new; path=/';
   return new Response(JSON.stringify({message:'refreshed'}));
  }
  const count=requests.get(path)||0;requests.set(path,count+1);
  return new Response(JSON.stringify(count?{ok:true}:{error:{message:'Expired'}}),{status:count?200:401});
 });
 const result=await Promise.all([api('/users/me'),api('/users/me/memberships')]);
 expect(rotations).toBe(1);expect(result).toEqual([{ok:true},{ok:true}]);
});
it('does not echo HTML proxy failures or retry indefinitely',async()=>{
 vi.spyOn(globalThis,'fetch').mockResolvedValue(new Response('<html>private server details</html>',{status:502}));
 await expect(api('/users/me')).rejects.toThrow('Request failed. Please try again.');
 expect(fetch).toHaveBeenCalledTimes(1);
});

it('sends same-origin credentials and the current CSRF header',async()=>{
 document.cookie='csrf_token=csrf-fixture; path=/';
 vi.spyOn(globalThis,'fetch').mockResolvedValue(new Response(JSON.stringify({saved:true})));
 expect(await api('/users/me','PATCH',{first_name:'Fictional'})).toEqual({saved:true});
 expect(fetch).toHaveBeenCalledWith('/api/v1/users/me',expect.objectContaining({method:'PATCH',credentials:'same-origin',headers:expect.objectContaining({'X-CSRF-Token':'csrf-fixture','Content-Type':'application/json'}),body:JSON.stringify({first_name:'Fictional'})}));
});
it('propagates failed refresh without an infinite retry loop',async()=>{
 vi.spyOn(globalThis,'fetch').mockResolvedValue(new Response(JSON.stringify({error:{message:'Session expired'}}),{status:401}));
 await expect(api('/users/me')).rejects.toThrow('Session expired');
 expect(fetch).toHaveBeenCalledTimes(2); // original request plus one refresh
});
it('retries a private request only once even if refresh succeeds',async()=>{
 vi.spyOn(globalThis,'fetch')
  .mockResolvedValueOnce(new Response('{}',{status:401}))
  .mockResolvedValueOnce(new Response(JSON.stringify({message:'Refreshed'})))
  .mockResolvedValueOnce(new Response(JSON.stringify({error:{message:'Revoked'}}),{status:401}));
 await expect(api('/users/me')).rejects.toThrow('Revoked');
 expect(fetch).toHaveBeenCalledTimes(3);
});
it('reuses a rotation completed by another tab while waiting for a lock',async()=>{
 document.cookie='csrf_token=before; path=/';
 const locks={request:vi.fn(async(_name:string,rotate:()=>Promise<void>)=>{
  document.cookie='csrf_token=after; path=/';
  await rotate();
 })};
 const previous=Object.getOwnPropertyDescriptor(navigator,'locks');
 Object.defineProperty(navigator,'locks',{value:locks,configurable:true});
 try{
  vi.spyOn(globalThis,'fetch')
   .mockResolvedValueOnce(new Response('{}',{status:401}))
   .mockResolvedValueOnce(new Response(JSON.stringify({ok:true})));
  expect(await api('/users/me')).toEqual({ok:true});
  expect(fetch).toHaveBeenCalledTimes(2); // no second refresh after cookie generation changes
  expect(locks.request).toHaveBeenCalled();
 }finally{
  if(previous)Object.defineProperty(navigator,'locks',previous);
  else Reflect.deleteProperty(navigator,'locks');
 }
});

it('lets login navigate locally while invalidating other tabs in both directions', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('{}'));
  const peer = new BroadcastChannel('campus-account-change');
  const reset = vi.fn();
  const unsubscribe = onExternalAccountChange(reset);
  try {
    const message = new Promise(resolve => {
      peer.onmessage = event => resolve(event.data);
    });
    await api('/auth/login', 'POST', {});
    expect(await message).toBe('changed');
    expect(reset).not.toHaveBeenCalled();
    peer.postMessage('changed');
    await vi.waitFor(() => expect(reset).toHaveBeenCalledTimes(1));
  } finally {
    unsubscribe();
    peer.close();
  }
});
