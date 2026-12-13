import React from 'react';
import {it,expect,vi,afterEach} from 'vitest';
import {render,screen,fireEvent,cleanup} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {RegisterInstitution} from './register';
vi.mock('@/services/api',()=>({api:vi.fn()}));
import {api} from '@/services/api';
afterEach(()=>{cleanup();vi.mocked(api).mockReset();});
function renderForm(){render(<QueryClientProvider client={new QueryClient()}><RegisterInstitution/></QueryClientProvider>);}
it('requires a valid name and slug before requesting platform review',async()=>{
 renderForm();
 fireEvent.click(screen.getByRole('button',{name:'Submit for verification'}));
 await screen.findByRole('alert');
 expect(api).not.toHaveBeenCalled();
});
it('submits institution details for review without granting an administrative role',async()=>{
 vi.mocked(api).mockResolvedValue({id:'pending-institution'});
 renderForm();
 fireEvent.change(screen.getByLabelText('Name'),{target:{value:'Fictional College'}});
 fireEvent.change(screen.getByLabelText('Slug'),{target:{value:'fictional-college'}});
 fireEvent.click(screen.getByRole('button',{name:'Submit for verification'}));
 await screen.findByText('Submitted for review');
 expect(api).toHaveBeenCalledWith('/institutions','POST',{name:'Fictional College',slug:'fictional-college',institution_type:'school'});
});
