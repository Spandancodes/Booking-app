import {Protected} from '@/components/protected';
import {Security} from '@/features/users/security';
export default function Page(){return <Protected><Security/></Protected>;}
