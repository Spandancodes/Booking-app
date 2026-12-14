import type {Metadata} from 'next';
import Link from 'next/link';
import {Providers} from '@/components/providers';
import './globals.css';
export const metadata:Metadata={title:'Campus — Account portal',description:'School and college account management'};
export default function Layout({children}:{children:React.ReactNode}){return <html lang="en"><body><Providers><nav aria-label="Main"><Link href="/">Campus</Link><Link href="/dashboard">Dashboard</Link><Link href="/dashboard/profile">Profile</Link><Link href="/dashboard/security">Security</Link><Link href="/dashboard/institutions">Institutions</Link><Link href="/institution/members">Manage members</Link><Link href="/admin/verifications">Verifications</Link><Link href="/events">Events</Link><Link href="/organizer">Organizer</Link><Link href="/institution/events/approvals">Event approvals</Link></nav><main>{children}</main></Providers></body></html>;}
