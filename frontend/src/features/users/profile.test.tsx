import React from 'react';
import {it,expect,vi} from 'vitest';
import {render,screen,fireEvent} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {Profile} from './profile';
vi.mock('@/services/api',()=>({api:vi.fn(async(path:string,method:string,body:unknown)=>method==='PATCH'?body:{first_name:'Fictional',last_name:'Student',phone:''})}));
import {api} from '@/services/api';
it('saves edited profile through the API',async()=>{
 render(<QueryClientProvider client={new QueryClient()}><Profile/></QueryClientProvider>);
 const input=await screen.findByDisplayValue('Fictional');
 fireEvent.change(input,{target:{value:'Updated'}});
 fireEvent.click(screen.getByRole('button',{name:'Save profile'}));
 await screen.findByRole('status');
 expect(api).toHaveBeenCalledWith('/users/me','PATCH',{first_name:'Updated',last_name:'Student',phone:''});
});
