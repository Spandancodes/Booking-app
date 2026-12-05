import React from 'react';
import {it,expect,vi} from 'vitest';
import {render,screen,fireEvent} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {AuthForm} from './form';
vi.mock('next/navigation',()=>({useRouter:()=>({push:vi.fn()})}));
it('rejects invalid registration before sending a request',async()=>{
 const fetch=vi.spyOn(globalThis,'fetch');
 render(<QueryClientProvider client={new QueryClient()}><AuthForm mode="register"/></QueryClientProvider>);
 fireEvent.click(screen.getByRole('button',{name:'Continue'}));
 expect((await screen.findAllByRole('alert')).length).toBeGreaterThan(0);
 expect(fetch).not.toHaveBeenCalled();
});
