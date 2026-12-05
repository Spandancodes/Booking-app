import {Protected} from '@/components/protected';
import {Profile} from '@/features/users/profile';
export default function Page(){return <Protected><Profile/></Protected>;}
