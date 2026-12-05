'use client';
import {useQuery} from '@tanstack/react-query';
import Link from 'next/link';
import {api} from '@/services/api';
export function Protected({children}:{children:React.ReactNode}){const user=useQuery({queryKey:['me'],queryFn:()=>api('/users/me')});if(user.isPending)return <p role="status">Loading account…</p>;if(user.error)return <><p role="alert">{user.error.message}</p><Link href="/login">Sign in</Link></>;return <>{!user.data.email_verified_at&&<p role="alert">Verify your email before requesting membership.</p>}{children}</>;}
