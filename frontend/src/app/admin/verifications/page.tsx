import {Protected} from '@/components/protected';
import {Administration} from '@/features/institutions/admin';
export default function Page(){return <Protected><Administration platform/></Protected>;}
