import React from 'react';
import {it,expect,vi,afterEach} from 'vitest';
import {render,screen,fireEvent,cleanup} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {Institutions} from './browser';
vi.mock('@/services/api',()=>({api:vi.fn(async(path:string,method:string)=>method==='POST'?{message:'Requested'}:path.includes('/institutions?')?[{id:'institution',name:'Lab College',institution_type:'college'}]:[])}));
import {api} from '@/services/api';
afterEach(()=>{cleanup();vi.mocked(api).mockClear();});
it('blocks academic submission with no education level',async()=>{
 render(<QueryClientProvider client={new QueryClient()}><Institutions/></QueryClientProvider>);
 fireEvent.click(await screen.findByRole('button',{name:'Select Lab College'}));
 fireEvent.click(screen.getByRole('button',{name:'Request membership'}));
 await screen.findByRole('alert');
 expect(vi.mocked(api).mock.calls.some(call=>call[1]==='POST')).toBe(false);
});
it('displays an empty membership state',async()=>{
 render(<QueryClientProvider client={new QueryClient()}><Institutions/></QueryClientProvider>);
 expect((await screen.findByText('No memberships yet.')).textContent).toBe('No memberships yet.');
});
