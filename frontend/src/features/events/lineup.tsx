"use client";
import React, { useState } from "react";
import Link from "next/link";
import { z } from "zod";
import { artist, options, Feedback, useSave } from "./artists";
import { host, label, localTime, message, useResource, usePages } from "./data";

const config = z.object({
  kind: z.string(),
  audience: z.string(),
  details: z.record(z.string(), z.string()),
});
const bill = z.object({
  id: z.uuid(),
  snapshot: z.object({ name: z.string(), genres: z.array(z.string()) }),
  billing_order: z.number(),
  billing_role: z.string(),
  announcement_status: z.string(),
});
const stage = host.extend({
  venue_id: z.uuid(),
  capacity: z.number().nullable(),
  display_order: z.number(),
});
const set = z.object({
  id: z.uuid(),
  event_artist_id: z.uuid(),
  stage_id: z.uuid().nullable(),
  schedule_id: z.uuid(),
  performance_type: z.string(),
});
const workspace = z.object({
  version: z.number(),
  status: z.string(),
  fields: z.record(z.string(), z.array(z.string())),
  config: config.optional(),
  artists: z.array(bill).default([]),
  stages: z.array(stage).default([]),
  performances: z.array(set).default([]),
});
const session = z.object({
  id: z.uuid(),
  title: z.string(),
  start_at: z.string(),
  end_at: z.string(),
  status: z.string(),
});
export const show = z.object({
  config: config.or(z.object({})),
  lineup: z.array(
    z.object({
      name: z.string(),
      genres: z.array(z.string()),
      slug: z.string(),
      role: z.string(),
    }),
  ),
  sets: z.array(
    z.object({
      artist: z.string(),
      kind: z.string(),
      stage: z.string().nullable(),
      start_at: z.string(),
      end_at: z.string(),
    }),
  ),
});
export function Timetable({ data }: { data: z.infer<typeof show> }) {
  const [stage, select] = useState("");
  const stages = Array.from(
    new Set(data.sets.map((s) => s.stage).filter(Boolean)),
  );
  const sets = data.sets.filter((s) => !stage || s.stage === stage);
  const c = data.config;
  return (
    <>
      {"kind" in c && (
        <>
          <h2>
            {label(c.kind)} · {label(c.audience)}
          </h2>
          {Object.entries(c.details).map(([key, value]) => (
            <p key={key}>
              <strong>{key}</strong> {value}
            </p>
          ))}
        </>
      )}
      {!!data.lineup.length && <h2>Artist lineup</h2>}
      {data.lineup.map((a) => (
        <article key={a.slug}>
          <Link href={"/artists/" + a.slug}>{a.name}</Link>
          <strong>{label(a.role)}</strong>
          {a.genres.join(", ")}
        </article>
      ))}
      {!!data.sets.length && <h2>Performance timetable</h2>}
      {stages.length > 1 && (
        <label>
          Filter stage
          <select onChange={(e) => select(e.target.value)}>
            <option value="">All stages</option>
            {stages.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
      )}
      {sets.map((s, i) => (
        <React.Fragment key={i}>
          {(!i ||
            new Date(s.start_at).toDateString() !==
              new Date(sets[i - 1].start_at).toDateString()) && (
            <h3>{new Date(s.start_at).toDateString()}</h3>
          )}
          <article>
            <strong>
              {s.stage} · {s.artist}
            </strong>
            {label(s.kind)} · {localTime(s.start_at)} – {localTime(s.end_at)}
          </article>
        </React.Fragment>
      ))}
    </>
  );
}

export function Lineup({ id }: { id: string }) {
  const root = "/events/" + id;
  const w = useResource(root + "/program", workspace);
  const rooms = useResource(
    root + "/configuration",
    z.object({ venues: z.array(host) }),
    !!w.data,
  );
  const slots = usePages(root + "/schedules", session, !!w.data);
  const [q, search] = useState(""),
    [kind, choose] = useState("");
  const directory = useResource(
    "/artists?q=" + encodeURIComponent(q),
    z.array(artist),
    w.data?.status === "draft",
  );
  const save = useSave();
  const problem = w.error || rooms.error || slots.error;
  if (problem) return <p role="alert">{message(problem)}</p>;
  if (!w.data || !rooms.data || !slots.data)
    return <p role="status">Loading program…</p>;
  const { version, artists, stages, performances, status, config, fields } =
    w.data;
  const selected = kind || config?.kind || "general";
  const draft = status === "draft";
  const sessions = slots.data;
  const when = (id: string) => sessions.find((s) => s.id === id);
  function submit(path: string, item?: string) {
    return (e: React.FormEvent<HTMLFormElement>) => {
      e.preventDefault();
      const d = new FormData(e.currentTarget);
      const body: Record<string, unknown> = { version };
      for (const [k, v] of d.entries())
        body[k] = ["billing_order", "display_order", "capacity"].includes(k)
          ? v === ""
            ? null
            : Number(v)
          : v || null;
      if (path === "program") {
        body.details = Object.fromEntries(
          fields[selected].map((key) => [key, d.get(key)]),
        );
        for (const key of fields[selected]) delete body[key];
      }
      save.mutate({
        path: root + "/" + path + (item ? "/" + item : ""),
        method: item ? "PATCH" : path === "program" ? "PUT" : "POST",
        body,
      });
    };
  }
  function remove(path: string, key: string) {
    return (
      <button
        type="button"
        onClick={() =>
          save.mutate({
            path: root + "/" + path + "/" + key + "?version=" + version,
            method: "DELETE",
          })
        }
      >
        Remove{" "}
        {path === "artists"
          ? "artist"
          : path === "stages"
            ? "stage"
            : "performance"}
      </button>
    );
  }
  function billing(a?: z.infer<typeof bill>) {
    return (
      <form onSubmit={submit("artists", a?.id)}>
        {!a && (
          <>
            <label>
              Search verified artists
              <input
                type="search"
                value={q}
                onChange={(e) => search(e.target.value)}
              />
            </label>
            {directory.error ? (
              <p role="alert">Directory unavailable</p>
            ) : (
              <label>
                Performer
                <select required name="artist_id">
                  <option value="">Choose artist</option>
                  {directory.data?.map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </>
        )}
        <label>
          Billing role
          <select name="billing_role" defaultValue={a?.billing_role}>
            {options([
              "headliner",
              "support",
              "opening",
              "guest",
              "resident",
              "host",
              "emcee",
              "other",
            ])}
          </select>
        </label>
        <label>
          Billing order
          <input
            type="number"
            min="0"
            max="10000"
            name="billing_order"
            required
            defaultValue={a?.billing_order ?? artists.length}
          />
        </label>
        <label>
          Announcement
          <select
            name="announcement_status"
            defaultValue={a?.announcement_status}
          >
            {options(["draft", "confirmed", "announced", "withdrawn"])}
          </select>
        </label>
        <button disabled={!a && !directory.data}>
          {a ? "Update billing" : "Add artist"}
        </button>
        {a && remove("artists", a.id)}
      </form>
    );
  }
  function room(a?: z.infer<typeof stage>) {
    return (
      <form onSubmit={submit("stages", a?.id)}>
        <label>
          Stage name
          <input required minLength={2} name="name" defaultValue={a?.name} />
        </label>
        <label>
          Stage venue
          <select required name="venue_id" defaultValue={a?.venue_id}>
            {rooms.data?.venues.map((v) => (
              <option value={v.id} key={v.id}>
                {v.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Stage capacity
          <input
            type="number"
            min={1}
            name="capacity"
            defaultValue={a?.capacity ?? ""}
          />
        </label>
        <label>
          Stage order
          <input
            required
            type="number"
            min={0}
            name="display_order"
            defaultValue={a?.display_order ?? stages.length}
          />
        </label>
        <button>{a ? "Update stage" : "Add stage"}</button>
        {a && remove("stages", a.id)}
      </form>
    );
  }
  function performance(p?: z.infer<typeof set>) {
    return (
      <form onSubmit={submit("performances", p?.id)}>
        <label>
          Performing artist
          <select
            name="event_artist_id"
            required
            defaultValue={p?.event_artist_id}
          >
            {artists
              .filter((a) =>
                ["announced", "confirmed"].includes(a.announcement_status),
              )
              .map((a) => (
                <option key={a.id} value={a.id}>
                  {a.snapshot.name}
                </option>
              ))}
          </select>
        </label>
        <label>
          Scheduled session
          <select name="schedule_id" required defaultValue={p?.schedule_id}>
            {sessions
              .filter((s) => s.status === "active")
              .map((s) => (
                <option key={s.id} value={s.id}>
                  {s.title} · {localTime(s.start_at)} – {localTime(s.end_at)}
                </option>
              ))}
          </select>
        </label>
        <label>
          Performance stage
          <select name="stage_id" defaultValue={p?.stage_id || ""}>
            <option value="">No stage</option>
            {stages.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Performance type
          <select name="performance_type" defaultValue={p?.performance_type}>
            {options([
              "dj_set",
              "live",
              "opening",
              "guest",
              "collaboration",
              "other",
            ])}
          </select>
        </label>
        <button>{p ? "Update performance" : "Add performance"}</button>
        {p && remove("performances", p.id)}
      </form>
    );
  }
  return (
    <section className="events">
      <h1>Lineup and program</h1>
      <nav className="event-toolbar">
        <Link href={"/organizer" + root + "/preview"}>Back to preview</Link>
        <Link href={"/organizer" + root + "/configure"}>Manage sessions</Link>
        <Link href="/organizer/artists">Manage artists</Link>
      </nav>
      <p>
        {label(status)} · Version {version}. Changes require a draft and renewed
        approval. Times use your local timezone.
      </p>
      <Feedback save={save} />
      <fieldset disabled={!draft || save.isPending} key={version}>
        <legend>Program details</legend>
        <form onSubmit={submit("program")}>
          <label>
            Program type
            <select
              name="kind"
              value={selected}
              onChange={(e) => choose(e.target.value)}
            >
              {options(Object.keys(fields))}
            </select>
          </label>
          <label>
            Audience policy
            <select name="audience" defaultValue={config?.audience}>
              {options([
                "standard",
                "all_ages",
                "age_restricted",
                "supervised",
                "adult_only",
              ])}
            </select>
          </label>
          {fields[selected].map((key) => (
            <label key={key}>
              {key}
              <input
                required
                name={key}
                maxLength={500}
                defaultValue={config?.details[key]}
              />
            </label>
          ))}
          <button>Save program</button>
        </form>
        <h2>Billing</h2>
        {!artists.length && <p>No artists booked.</p>}
        {[...artists]
          .sort((a, b) => a.billing_order - b.billing_order)
          .map((a) => (
            <article key={a.id}>
              <strong>
                {a.snapshot.name} · {label(a.billing_role)} ·{" "}
                {a.announcement_status}
              </strong>
              {a.snapshot.genres.join(", ")}
              {draft && (
                <details>
                  <summary>Edit billing</summary>
                  {billing(a)}
                </details>
              )}
            </article>
          ))}
        {draft && billing()}
        <h2>Stages</h2>
        {[...stages]
          .sort((a, b) => a.display_order - b.display_order)
          .map((s) => (
            <article key={s.id}>
              <strong>{s.name}</strong>
              {rooms.data?.venues.find((v) => v.id === s.venue_id)?.name} ·{" "}
              {s.capacity ?? "Venue capacity"}
              {draft && (
                <details>
                  <summary>Edit stage</summary>
                  {room(s)}
                </details>
              )}
            </article>
          ))}
        {draft && room()}
        <h2>Performances</h2>
        <p>
          Set times in Manage sessions. Unlink a performance before moving or
          cancelling its session.
        </p>
        {[...performances]
          .sort((a, b) =>
            (when(a.schedule_id)?.start_at || "").localeCompare(
              when(b.schedule_id)?.start_at || "",
            ),
          )
          .map((p) => {
            const s = when(p.schedule_id);
            return (
              <article key={p.id}>
                <strong>
                  {
                    artists.find((a) => a.id === p.event_artist_id)?.snapshot
                      .name
                  }{" "}
                  · {s?.title} · {stages.find((a) => a.id === p.stage_id)?.name}
                </strong>
                {s && localTime(s.start_at) + " – " + localTime(s.end_at)} ·{" "}
                {label(p.performance_type)}
                {draft && (
                  <details>
                    <summary>Edit performance</summary>
                    {performance(p)}
                  </details>
                )}
              </article>
            );
          })}
        {draft && performance()}
      </fieldset>
    </section>
  );
}
