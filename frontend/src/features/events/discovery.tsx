"use client";
import { Program } from "./program";
import React, { useState } from "react";
import Link from "next/link";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import {
  category,
  localTime,
  published,
  usePages,
  useResource,
  type PublicEvent,
} from "./data";

function Summary({ event: e }: { event: PublicEvent }) {
  return (
    <>
      <p>
        {e.institution} · {e.event_format}
        {e.venue ? " · " + e.venue : ""}
      </p>
      <p>
        {localTime(e.start_at)} – {localTime(e.end_at)} (
        {Intl.DateTimeFormat().resolvedOptions().timeZone})
      </p>
      <p className="event-tags">{e.categories.join(" · ")}</p>
      <p>{e.short_description}</p>
    </>
  );
}

export function Discovery() {
  const [selected, setSelected] = useState("");
  const [page, setPage] = useState(0);
  const categories = usePages("/categories", category);
  const size = 10;
  const q = useResource(
    "/public/events?limit=11&offset=" +
      page * size +
      (selected ? "&category_id=" + selected : ""),
    z.array(published),
  );
  return (
    <section className="events">
      <h1>Campus events</h1>
      <Link href="/artists">Browse artists</Link>
      <label>
        Browse by category
        <select
          value={selected}
          onChange={(e) => {
            setSelected(e.target.value);
            setPage(0);
          }}
        >
          <option value="">All categories</option>
          {categories.data?.map((c) => (
            <option value={c.id} key={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </label>
      {categories.error && <p role="alert">Categories unavailable.</p>}
      {q.error ? (
        <p role="alert">
          Could not load events.{" "}
          <button onClick={() => q.refetch()}>Try again</button>
        </p>
      ) : q.isPending ? (
        <p role="status">Loading events…</p>
      ) : !q.data.length ? (
        <p>No published events here yet.</p>
      ) : (
        q.data.slice(0, size).map((e) => (
          <article key={e.key}>
            <h2>
              <Link href={"/events/" + e.key}>{e.title}</Link>
            </h2>
            <Summary event={e} />
          </article>
        ))
      )}
      <div className="event-toolbar">
        <Button
          variant="outline"
          disabled={!page}
          onClick={() => setPage(page - 1)}
        >
          Previous
        </Button>
        <span>Page {page + 1}</span>
        <Button
          variant="outline"
          disabled={!q.data || q.data.length <= size}
          onClick={() => setPage(page + 1)}
        >
          Next
        </Button>
      </div>
    </section>
  );
}

export function PublicDetail({ slug }: { slug: string }) {
  const q = useResource(
    "/public/events/" + encodeURIComponent(slug),
    published,
  );
  return (
    <section className="events">
      <Link href="/events">All events</Link>
      {q.error ? (
        <p role="alert">
          This event is unavailable. It may have been cancelled or withdrawn.
        </p>
      ) : q.isPending ? (
        <p role="status">Loading event…</p>
      ) : (
        <>
          <h1>{q.data.title}</h1>
          <Summary event={q.data} />
          <Program id={q.data.key.slice(-36)} />
          <h2>About the event</h2>
          <p className="whitespace-pre-wrap">{q.data.description}</p>
          {q.data.rules && (
            <>
              <h2>Rules</h2>
              <p className="whitespace-pre-wrap">{q.data.rules}</p>
            </>
          )}
        </>
      )}
    </section>
  );
}
