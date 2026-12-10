'use client';
import {useQuery,useMutation,useQueryClient} from '@tanstack/react-query';
import {useForm} from 'react-hook-form';
import {zodResolver} from '@hookform/resolvers/zod';
import {z} from 'zod';
import {api} from '@/services/api';
import {Button} from '@/components/ui/button';
const schema=z.object({first_name:z.string().min(1).max(80),last_name:z.string().min(1).max(80),phone:z.string().max(30).nullable()});
type Values=z.infer<typeof schema>;
export function Profile(){const client=useQueryClient();const query=useQuery({queryKey:['me'],queryFn:()=>api<Values>('/users/me')});const {register,handleSubmit,formState:{errors}}=useForm<Values>({resolver:zodResolver(schema),values:query.data});const save=useMutation({mutationFn:(v:Values)=>api('/users/me','PATCH',v),onSuccess:()=>client.invalidateQueries({queryKey:['me']})});return <><h1>Your private profile</h1><form onSubmit={handleSubmit(v=>save.mutate(v))}>{(['first_name','last_name','phone'] as const).map(k=><label key={k}>{k.replace('_',' ')}<input {...register(k)}/>{errors[k]&&<span role="alert">{errors[k]?.message}</span>}</label>)}<Button disabled={save.isPending}>Save profile</Button></form>{save.error&&<p role="alert">{save.error.message}</p>}{save.isSuccess&&<p role="status">Profile saved</p>}</>;}
