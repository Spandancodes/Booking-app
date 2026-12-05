'use client';
import {useForm} from 'react-hook-form';
import {z} from 'zod';
import {zodResolver} from '@hookform/resolvers/zod';
import {useMutation} from '@tanstack/react-query';
import {api} from '@/services/api';
import {Button} from '@/components/ui/button';
const schema=z.object({name:z.string().min(2),slug:z.string().regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/),institution_type:z.enum(['school','college','university'])});
export function RegisterInstitution(){const {register,handleSubmit,formState:{errors}}=useForm<z.infer<typeof schema>>({resolver:zodResolver(schema)});const save=useMutation({mutationFn:(body:z.infer<typeof schema>)=>api('/institutions','POST',body)});return <><h1>Register an institution</h1><p>Sign in with a verified email. A platform administrator reviews each request before granting access.</p><form onSubmit={handleSubmit(v=>save.mutate(v))}><label>Name<input {...register('name')}/></label><label>Slug<input {...register('slug')}/></label><label>Type<select {...register('institution_type')}><option>school</option><option>college</option><option>university</option></select></label>{Object.keys(errors).length>0&&<p role="alert">Check the name and slug.</p>}<Button disabled={save.isPending}>Submit for verification</Button></form>{save.error&&<p role="alert">{save.error.message}</p>}{save.isSuccess&&<p role="status">Submitted for review</p>}</>;}
