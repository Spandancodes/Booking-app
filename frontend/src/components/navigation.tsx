"use client";
import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { usePathname } from "next/navigation";
import { api } from "@/services/api";
import { useAccount } from "@/features/discovery/account";

export function Navigation() {
  const path = usePathname();
  return <Menu key={path} />;
}
function Menu() {
  const user = useAccount();
  const id = user.data?.id;
  const memberships = useQuery({
    queryKey: ["nav", id],
    enabled: !!id,
    queryFn: () =>
      api<{ status: string; roles: string[] }[]>("/users/me/memberships"),
  });
  const roles =
    memberships.data
      ?.filter((m) => m.status === "active")
      .flatMap((m) => m.roles) || [];
  const admin =
    user.data?.platform_admin || roles.includes("institution_admin");
  return (
    <nav aria-label="Main" className="site-nav">
      <Link href="/" className="home-link">
        Campus
      </Link>
      <Link href="/events">Events</Link>
      {id ? (
        <>
          <Link href="/saved">Saved</Link>
          <Link href="/dashboard">Dashboard</Link>
          <details>
            <summary>Account</summary>
            <div>
              <Link href="/dashboard/profile">Profile</Link>
              <Link href="/dashboard/security">Security</Link>
              <Link href="/dashboard/institutions">Institutions</Link>
              <Link href="/preferences">Interests</Link>
              {(admin || roles.includes("organizer")) && (
                <Link href="/organizer">Organizer</Link>
              )}
              {admin && (
                <>
                  <Link href="/institution/members">Manage members</Link>
                  <Link href="/institution/events/approvals">
                    Event approvals
                  </Link>
                </>
              )}
              {user.data?.platform_admin && (
                <Link href="/admin/verifications">Verifications</Link>
              )}
            </div>
          </details>
        </>
      ) : (
        <>
          <Link href="/login" aria-label="Account sign in">
            Sign in
          </Link>
          <Link href="/register">Create account</Link>
        </>
      )}
    </nav>
  );
}
export function OnboardingLink() {
  const user = useAccount();
  const rows = useQuery({
    queryKey: ["nav", user.data?.id],
    enabled: !!user.data,
    queryFn: () => api<unknown[]>("/users/me/memberships"),
  });
  return rows.data?.length === 0 ? (
    <Link href="/onboarding">Complete onboarding</Link>
  ) : null;
}
