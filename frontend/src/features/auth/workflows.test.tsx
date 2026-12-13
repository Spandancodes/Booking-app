import React from 'react';
import {afterEach,beforeEach,it,expect,vi} from 'vitest';
import {cleanup,render,screen,fireEvent,waitFor} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {AuthForm} from './form';
const {push}=vi.hoisted(()=>({push:vi.fn()}));
vi.mock('next/navigation',()=>({useRouter:()=>({push})}));
vi.mock('@/services/api',()=>({api:vi.fn()}));
import {api} from '@/services/api';
afterEach(cleanup);
beforeEach(()=>{vi.mocked(api).mockReset();push.mockReset();});
function arrange(mode:'login'|'register'){
 // Real form, resolver, QueryClient and DOM; only the network boundary/router are mocked.
 render(<QueryClientProvider client={new QueryClient({defaultOptions:{mutations:{retry:false}}})}><AuthForm mode={mode}/></QueryClientProvider>);
 if(mode==='register'){
  fireEvent.change(screen.getByLabelText('first name'),{target:{value:'Fictional'}});
  fireEvent.change(screen.getByLabelText('last name'),{target:{value:'Student'}});
 }
 fireEvent.change(screen.getByLabelText('email'),{target:{value:'student@example.org'}});
 fireEvent.change(screen.getByLabelText('password'),{target:{value:'laboratory-password-123'}});
}
it('submits valid registration data and displays the generic success',async()=>{
 vi.mocked(api).mockResolvedValue({message:'Check your email'});
 arrange('register');
 fireEvent.click(screen.getByRole('button',{name:'Continue'}));
 await screen.findByText('Check your email');
 expect(api).toHaveBeenCalledWith('/auth/register','POST',{first_name:'Fictional',last_name:'Student',email:'student@example.org',password:'laboratory-password-123'});
 expect(push).not.toHaveBeenCalled();
});
it('disables submission while the same request is pending',async()=>{
 // A controlled promise reproduces slow network behavior without arbitrary sleeps.
 let finish!:(value:Record<string,unknown>)=>void;
 vi.mocked(api).mockImplementation(()=>new Promise(resolve=>{finish=resolve;}) as ReturnType<typeof api>);
 arrange('login');
 fireEvent.click(screen.getByRole('button',{name:'Continue'}));
 const pending=await screen.findByRole('button',{name:'Please wait…'});
 expect((pending as HTMLButtonElement).disabled).toBe(true);
 fireEvent.click(pending);
 expect(api).toHaveBeenCalledTimes(1);
 finish({message:'Signed in'});
 await waitFor(()=>expect(push).toHaveBeenCalledWith('/onboarding'));
});
it.each(['Invalid email or password','Check the submitted fields','Network unavailable'])('renders failure feedback: %s',async(message)=>{
 vi.mocked(api).mockRejectedValue(new Error(message));
 arrange('login');
 fireEvent.click(screen.getByRole('button',{name:'Continue'}));
 expect((await screen.findByRole('alert')).textContent).toContain(message);
 expect(push).not.toHaveBeenCalled();
});
it.each([11,129])('rejects a registration password of length %s',async(length)=>{
 arrange('register');
 fireEvent.change(screen.getByLabelText('password'),{target:{value:'a'.repeat(length-1)+'1'}});
 fireEvent.click(screen.getByRole('button',{name:'Continue'}));
 await screen.findByRole('alert');
 expect(api).not.toHaveBeenCalled();
});
it.each([12,128])('accepts a registration password at the %s-character boundary',async(length)=>{
 vi.mocked(api).mockResolvedValue({message:'Check your email'});
 arrange('register');
 const value='a'.repeat(length-1)+'1';
 fireEvent.change(screen.getByLabelText('password'),{target:{value}});
 fireEvent.click(screen.getByRole('button',{name:'Continue'}));
 await screen.findByText('Check your email');
 expect(api).toHaveBeenCalledWith('/auth/register','POST',expect.objectContaining({password:value}));
});
