import React from 'react';
import {it,expect,vi,afterEach} from 'vitest';
import {render,screen,fireEvent,cleanup} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {Administration} from './admin';
vi.mock('@/services/api',()=>({api:vi.fn()}));
import {api} from '@/services/api';
afterEach(()=>{cleanup();vi.mocked(api).mockReset();});
it('targets the selected membership and refreshes its state after approval',async()=>{
 let status='pending';
 // Network boundary is mocked. Backend tenancy authorization is tested with PostgreSQL.
 vi.mocked(api).mockImplementation(async(path,method)=>{
  if(method==='POST'){status='active';return {message:'Approved'} as never;}
  if(path==='/users/me/memberships')return [{institution_id:'college',institution_name:'River College',roles:['institution_admin'],status:'active'}] as never;
  return [{id:'membership',institution_id:'college',user_id:'student',status}] as never;
 });
 render(<QueryClientProvider client={new QueryClient()}><Administration/></QueryClientProvider>);
 expect((await screen.findByRole('option',{name:'River College'})).getAttribute('value')).toBe('college');
 fireEvent.change(screen.getByLabelText('Institution'),{target:{value:'college'}});
 fireEvent.click(await screen.findByRole('button',{name:'Approve'}));
 await screen.findByText('student: active');
 expect(api).toHaveBeenCalledWith('/memberships/membership/approve','POST');
});
it('renders platform denial without private review rows',async()=>{
 vi.mocked(api).mockImplementation(async(path)=>{
  if(path==='/users/me/memberships')return [] as never;
  throw new Error('Permission denied');
 });
 render(<QueryClientProvider client={new QueryClient({defaultOptions:{queries:{retry:false}}})}><Administration platform/></QueryClientProvider>);
 await screen.findByRole('alert');
 expect(screen.queryByRole('article')).toBeNull();
 expect(screen.queryByRole('button',{name:'Approve'})).toBeNull();
});
