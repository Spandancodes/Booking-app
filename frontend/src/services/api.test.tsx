import {afterEach,it,expect,vi} from 'vitest';
import {api} from './api';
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
