import React from 'react';
import {it,expect,vi,afterEach} from 'vitest';
import {render,screen,fireEvent,waitFor,cleanup} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {Security} from './security';
const {replace}=vi.hoisted(()=>({replace:vi.fn()}));
vi.mock('next/navigation',()=>({useRouter:()=>({replace})}));
vi.mock('@/services/api',()=>({api:vi.fn(async(path:string)=>path.endsWith('/sessions')?[]:{message:'Signed out'})}));
afterEach(cleanup);
it('clears application-managed private caches when logging out',async()=>{
 const client=new QueryClient();
 client.setQueryData(['me'],{email:'private@example.org'});
 client.setQueryData(['memberships'],[{institution_id:'private-institution'}]);
 render(<QueryClientProvider client={client}><Security/></QueryClientProvider>);
 fireEvent.click(screen.getByRole('button',{name:'Log out'}));
 await waitFor(()=>expect(replace).toHaveBeenCalledWith('/login'));
 expect(client.getQueryData(['me'])).toBeUndefined();
 expect(client.getQueryData(['memberships'])).toBeUndefined();
});
