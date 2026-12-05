import Link from 'next/link';
export default function Home(){return <><h1>Your campus account</h1><p>A private place to manage your school and college memberships.</p><p className="mt-6 flex gap-6"><Link href="/register">Create account</Link><Link href="/login">Sign in</Link><Link href="/institutions/register">Register an institution</Link></p></>;}
