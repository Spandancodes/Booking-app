"use client";
import { Timetable, show } from "./lineup";
import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { z } from "zod";
import { useMutation } from "@tanstack/react-query";
import { useResource, localTime, request, label } from "./data";
import { Button } from "@/components/ui/button";

export const asset = z.object({
  id: z.uuid(),
  media_type: z.string(),
  display_order: z.number(),
});
const strings = z.array(z.string()).default([]);
export const restrictions = z.object({
  grades: strings,
  departments: strings,
  courses: strings,
  years: strings,
  levels: strings,
  active: z.boolean().optional(),
  verified: z.boolean().optional(),
  restricted: z.boolean().optional(),
  institutions: strings,
  minimum_age: z.number().nullable(),
  maximum_age: z.number().nullable(),
  guardian: z.boolean(),
  date: z.string().optional(),
});
const program = z.object({
  entertainment: show.optional(),
  title: z.string(),
  description: z.string(),
  start_at: z.string(),
  end_at: z.string(),
  rules: z.string().nullable(),
  sessions: z.array(
    z.object({
      title: z.string(),
      description: z.string().nullable(),
      format: z.string(),
      start_at: z.string(),
      end_at: z.string(),
      venue: z.string().nullable(),
    }),
  ),
  eligibility: z.array(restrictions),
  media: z.array(asset),
  children: z.array(z.object({ key: z.string(), title: z.string() })),
});

export function FilePreview({
  path,
  item,
}: {
  path: string;
  item: z.infer<typeof asset>;
}) {
  const src = "/api/v1" + path + "/media/" + item.id;
  return item.media_type === "brochure" ? (
    <a href={src} download>
      Download brochure
    </a>
  ) : (
    <a href={src}>
      <picture>
        <img
          alt={"Event " + item.media_type}
          src={src}
          className="max-h-80 object-contain"
        />
      </picture>
    </a>
  );
}

export function Program({
  id,
  invited = false,
}: {
  id: string;
  invited?: boolean;
}) {
  const path = invited ? "/events/" + id + "/audience" : "/public/events/" + id;
  const q = useResource(path + (invited ? "" : "/program"), program);
  const [check, setCheck] = useState(false);
  const me = useResource(
    "/events/" + id + "/eligibility/me",
    z.object({ outcome: z.string(), reasons: z.array(z.string()) }),
    check,
  );
  if (q.error) return <p role="alert">Program unavailable.</p>;
  if (!q.data) return <p role="status">Loading program…</p>;
  const p = q.data;
  return (
    <section className="events">
      {invited && (
        <>
          <h1>{p.title}</h1>
          <p>
            {localTime(p.start_at)} – {localTime(p.end_at)}
          </p>
          <p>{p.description}</p>
          <p>{p.rules}</p>
        </>
      )}
      {p.media.map((m) => (
        <FilePreview key={m.id} path={path} item={m} />
      ))}
      {p.entertainment && <Timetable data={p.entertainment} />}
      {p.children.length > 0 && <h2>Sub-events</h2>}
      {p.children.map((c) => (
        <Link key={c.key} href={"/events/" + c.key}>
          {c.title}
        </Link>
      ))}
      {p.sessions.length > 0 && <h2>Agenda</h2>}
      {p.sessions.map((s, i) => (
        <article key={i}>
          <strong>{s.title}</strong>
          {localTime(s.start_at)} – {localTime(s.end_at)} · {s.format} {s.venue}
          <p>{s.description}</p>
        </article>
      ))}
      <h2>Participation requirements</h2>
      {p.eligibility.map((r, i) => (
        <article key={i}>
          <strong>
            {i ? "Ancestor " + i : "This event"} · {r.date} UTC
          </strong>
          <p>
            Age {r.minimum_age ?? "any"} – {r.maximum_age ?? "no upper limit"}
          </p>
          {[
            ...r.levels,
            ...r.grades,
            ...r.departments,
            ...r.courses,
            ...r.years,
          ].join(" · ")}
          {r.active && <p>Active membership required</p>}
          {r.verified && <p>Verified membership required</p>}
          {r.restricted && (
            <p>
              {r.institutions.length
                ? "Selected institutions only"
                : "No institutions currently admitted"}
            </p>
          )}
          {r.guardian && <p>Guardian consent required</p>}
        </article>
      ))}
      <Button onClick={() => setCheck(true)}>Check my eligibility</Button>
      {check &&
        (me.error ? (
          <p role="alert">Sign in with a verified account to check.</p>
        ) : (
          <p role="status">
            {me.data
              ? [me.data.outcome, ...me.data.reasons].map(label).join(" · ")
              : "Checking…"}
          </p>
        ))}
    </section>
  );
}

export function Accept() {
  const router = useRouter();
  const token = useRef("");
  useEffect(() => {
    if (location.hash) {
      token.current =
        new URLSearchParams(location.hash.slice(1)).get("token") || "";
      history.replaceState(null, "", location.pathname);
    }
  }, []);
  const accept = useMutation({
    mutationFn: () =>
      request("/invitations/accept", z.object({ event_id: z.uuid() }), "POST", {
        token: token.current,
      }),
    onSuccess: (r) => {
      token.current = "";
      router.replace("/invited/" + r.event_id);
    },
  });
  return (
    <section className="events">
      <h1>Event invitation</h1>
      <p>Accept to view the event. Participation requirements still apply.</p>
      <Button
        disabled={accept.isPending || accept.isSuccess}
        onClick={() => accept.mutate()}
      >
        Accept invitation
      </Button>
      {accept.error && (
        <p role="alert">
          Invitation unavailable. Check your account and the original email.
        </p>
      )}
    </section>
  );
}
