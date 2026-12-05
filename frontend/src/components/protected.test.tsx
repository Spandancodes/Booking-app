import React from 'react';
import {it,expect,vi} from 'vitest';
import {render,screen} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {Protected} from './protected';
vi.mock('@/services/api',()=>({api:vi.fn(async()=>{throw new Error('Authentication required');})}));
it('withholds protected content when authentication fails',async()=>{
 render(<QueryClientProvider client={new QueryClient({defaultOptions:{queries:{retry:false}}})}><Protected>Private content</Protected></QueryClientProvider>);
 await screen.findByRole('link',{name:'Sign in'});
 expect(screen.queryByText('Private content')).toBeNull();
});
