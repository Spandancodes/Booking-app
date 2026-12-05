import {Protected} from '@/components/protected';
import Link from 'next/link';
export default function Page(){return <Protected><h1>Your dashboard</h1><p>Manage your private profile and institution memberships.</p><Link href='/onboarding'>Complete onboarding</Link></Protected>;}
