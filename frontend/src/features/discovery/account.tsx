"use client";
import React from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/services/api";

export type Option = { id: string; name: string; slug?: string; city?: string };
type Preferences = {
  topics?: string[];
  interests: Option[];
  artists: Option[];
  institutions: Option[];
};
type Account = {
  id: string;
  email_verified_at: string | null;
  platform_admin?: boolean;
};

export function useAccount() {
  const me = useQuery({
    queryKey: ["me"],
    queryFn: () =>
      api<Account>(
        "/users/me",
        "GET",
        undefined,
        document.cookie.includes("csrf_token="),
      ),
    retry: false,
    staleTime: 0,
    gcTime: 0,
  });
  return { ...me, data: me.error ? undefined : me.data };
}
export function useOptions(path: string) {
  return useQuery({
    queryKey: ["choices", path],
    queryFn: () => api<Option[]>(path),
  });
}
function usePreferences(id?: string) {
  return useQuery({
    queryKey: ["discovery", id, "preferences"],
    queryFn: () => api<Preferences>("/discovery/me"),
    enabled: !!id,
    staleTime: 0,
    gcTime: 0,
  });
}
export function useChange() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      path,
      remove = false,
      body,
    }: {
      path: string;
      remove?: boolean;
      body?: unknown;
    }) => api("/discovery/me/" + path, remove ? "DELETE" : "PUT", body),
    onSuccess: () => client.invalidateQueries({ queryKey: ["discovery"] }),
  });
}
export function Follow({
  kind,
  id,
}: {
  kind: "artists" | "institutions";
  id: string;
}) {
  const user = useAccount();
  const prefs = usePreferences(
    user.data?.email_verified_at ? user.data.id : undefined,
  );
  const action = useChange();
  if (user.isPending) return null;
  if (!user.data?.email_verified_at)
    return <Link href="/login">Sign in with a verified account to follow</Link>;
  const active = prefs.data?.[kind].some((row) => row.id === id);
  return (
    <div>
      <button
        className="market-action"
        disabled={!prefs.data || action.isPending}
        aria-pressed={!!active}
        onClick={() => action.mutate({ path: kind + "/" + id, remove: active })}
      >
        {active ? "Unfollow" : "Follow"}{" "}
        {kind === "artists" ? "artist" : "institution"}
      </button>
      {(action.error || prefs.error) && (
        <p role="alert">Could not update following.</p>
      )}
    </div>
  );
}
export function PreferencesPage() {
  const user = useAccount();
  const categories = useOptions("/categories?limit=100");
  const prefs = usePreferences(
    user.data?.email_verified_at ? user.data.id : undefined,
  );
  const change = useChange();
  if (user.isPending) return <p role="status">Loading account…</p>;
  if (!user.data?.email_verified_at)
    return (
      <Link href="/login">
        Sign in with a verified account to personalize discovery
      </Link>
    );
  if (prefs.error || categories.error)
    return <p role="alert">Preferences unavailable. Please reload.</p>;
  if (!prefs.data || !categories.data)
    return <p role="status">Loading preferences…</p>;
  const topics = prefs.data.topics || [];
  const ids = prefs.data.interests.map((x) => x.id);
  return (
    <section className="market">
      <h1>Your interests</h1>
      <p>
        Choose the events you want to see more often. All choices are optional.
      </p>
      <form
        className="interest-form"
        key={user.data.id + ids.join() + topics.join()}
        onSubmit={(e) => {
          e.preventDefault();
          change.mutate({
            path: "interests",
            body: {
              categories: new FormData(e.currentTarget).getAll("interest"),
              topics: new FormData(e.currentTarget).getAll("topic"),
            },
          });
        }}
      >
        <div className="interest-choices">
          {categories.data.map((c) => (
            <label key={c.id}>
              <input
                type="checkbox"
                name="interest"
                value={c.id}
                defaultChecked={ids.includes(c.id)}
              />
              {c.name}
            </label>
          ))}
        </div>
        <h2>Topics</h2>
        <div className="interest-choices">
          {[
            "Robotics",
            "Football",
            "Cricket",
            "Basketball",
            "Innovation",
            "EDM",
            "Techno",
          ].map((topic) => (
            <label key={topic}>
              <input
                type="checkbox"
                name="topic"
                value={topic}
                defaultChecked={topics.includes(topic)}
              />
              {topic}
            </label>
          ))}
        </div>
        <button className="market-action" disabled={change.isPending}>
          Save interests
        </button>
      </form>
      {change.isSuccess && (
        <p role="status">
          Preferences updated.{" "}
          <Link href="/?sort=recommended">See recommendations</Link>
        </p>
      )}
      {change.error && <p role="alert">Could not update preferences.</p>}
      {(["artists", "institutions"] as const).map((kind) => (
        <section key={kind}>
          <h2>Followed {kind}</h2>
          {prefs.data[kind].length === 0 && <p>None followed yet.</p>}
          {prefs.data[kind].map((x) => (
            <article className="follow-row" key={x.id}>
              <Link href={"/" + kind + "/" + (x.slug || x.id)}>{x.name}</Link>
              <Follow kind={kind} id={x.id} />
            </article>
          ))}
        </section>
      ))}
      <p className="mt-8">
        Reset removes interests and follows. Your saved events stay in place.
      </p>
      <button
        className="market-action"
        disabled={change.isPending}
        onClick={() => {
          if (confirm("Clear interests and follows?"))
            change.mutate({ path: "preferences", remove: true });
        }}
      >
        Reset personalization
      </button>
    </section>
  );
}
