"use client";
import React, { useState } from "react";
import Link from "next/link";
import { z } from "zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  host,
  label,
  localTime,
  message,
  refreshEvents,
  useResource,
} from "./data";
import { Follow } from "@/features/discovery/account";
import { api } from "@/services/api";

const types = [
  "dj",
  "singer",
  "band",
  "producer",
  "dancer",
  "dance_group",
  "comedian",
  "theatre",
  "other",
];
export const artist = host.extend({
  slug: z.string(),
  artist_type: z.string(),
  biography: z.string(),
  genres: z.array(host),
  image: z.boolean(),
});
const managed = artist.extend({ version: z.number(), status: z.string() });
const genre = host.extend({ version: z.number() });
export function options(items: string[]) {
  return items.map((i) => (
    <option key={i} value={i}>
      {i === "dj" ? "DJ" : label(i)}
    </option>
  ));
}
export function useSave() {
  const cache = useQueryClient();
  return useMutation({
    mutationFn: ({
      path,
      method,
      body,
    }: {
      path: string;
      method: string;
      body?: unknown;
    }) => api(path, method, body),
    onSuccess: () => refreshEvents(cache),
  });
}
export function Feedback({ save }: { save: ReturnType<typeof useSave> }) {
  return save.error ? (
    <p role="alert">{message(save.error)}</p>
  ) : save.isPending ? (
    <p role="status">Saving…</p>
  ) : save.isSuccess ? (
    <p role="status">Saved</p>
  ) : null;
}
function Profile({
  a,
  admin = false,
}: {
  a: z.infer<typeof artist>;
  admin?: boolean;
}) {
  return (
    <>
      <h2>{a.name}</h2>
      {a.image && (
        <picture>
          <img
            className="max-h-52 object-contain"
            alt={a.name}
            src={
              "/api/v1" +
              (admin ? "/admin" : "") +
              "/artists/" +
              a.id +
              "/image"
            }
          />
        </picture>
      )}
      <p>
        {label(a.artist_type)} · {a.genres.map((g) => g.name).join(", ")}
      </p>
      <p>{a.biography}</p>
    </>
  );
}
export function Directory() {
  const [q, search] = useState(""),
    [type, filter] = useState(""),
    [tag, select] = useState(""),
    [offset, page] = useState(0);
  const genres = useResource("/genres", z.array(host));
  const results = useResource(
    "/artists?q=" +
      encodeURIComponent(q) +
      "&limit=20&offset=" +
      offset +
      (type ? "&artist_type=" + type : "") +
      (tag ? "&genre_id=" + tag : ""),
    z.array(artist),
  );
  return (
    <section className="events">
      <h1>Artists</h1>
      <label>
        Search artists
        <input
          type="search"
          onChange={(e) => {
            search(e.target.value);
            page(0);
          }}
        />
      </label>
      <label>
        Genre
        <select
          onChange={(e) => {
            select(e.target.value);
            page(0);
          }}
        >
          <option value="">Any genre</option>
          {genres.data?.map((g) => (
            <option key={g.id} value={g.id}>
              {g.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        Artist type
        <select
          onChange={(e) => {
            filter(e.target.value);
            page(0);
          }}
        >
          <option value="">Any type</option>
          {options(types)}
        </select>
      </label>
      {results.error || genres.error ? (
        <p role="alert">Directory unavailable.</p>
      ) : !results.data ? (
        <p role="status">Loading artists…</p>
      ) : !results.data.length ? (
        <p>No matching artists.</p>
      ) : (
        results.data.map((a) => (
          <article key={a.id}>
            <Profile a={a} />
            <Link href={"/artists/" + a.slug}>
              Upcoming performances by {a.name}
            </Link>
          </article>
        ))
      )}
      <button disabled={!offset} onClick={() => page(offset - 20)}>
        Previous
      </button>
      <button
        disabled={results.data?.length !== 20}
        onClick={() => page(offset + 20)}
      >
        Next
      </button>
    </section>
  );
}
export function ArtistPage({ slug }: { slug: string }) {
  const a = useResource("/artists/by-slug/" + encodeURIComponent(slug), artist);
  const upcoming = useResource(
    "/artists/" + a.data?.id + "/performances",
    z.array(
      z.object({
        key: z.string(),
        title: z.string(),
        start_at: z.string(),
        stage: z.string().nullable(),
      }),
    ),
    !!a.data,
  );
  if (a.error) return <p role="alert">Artist unavailable.</p>;
  if (!a.data) return <p role="status">Loading artist…</p>;
  return (
    <section className="events">
      <Link href="/artists">All artists</Link>
      <Profile a={a.data} />
      <Follow kind="artists" id={a.data.id} />
      <Link href={"/?artist_id=" + a.data.id}>
        Explore events with {a.data.name}
      </Link>
      {a.data.genres.map((g) => (
        <Link key={g.id} href={"/?genre_id=" + g.id}>
          More {g.name} events
        </Link>
      ))}
      <h2>Upcoming performances</h2>
      {upcoming.error ? (
        <p role="alert">Schedule unavailable.</p>
      ) : !upcoming.data ? (
        <p>Loading…</p>
      ) : !upcoming.data.length ? (
        <p>No announced appearances.</p>
      ) : (
        upcoming.data.map((u, i) => (
          <article key={i}>
            <Link href={"/events/" + u.key}>{u.title}</Link>{" "}
            {localTime(u.start_at)} · {u.stage}
          </article>
        ))
      )}
    </section>
  );
}
export function ArtistDesk({ admin = false }: { admin?: boolean }) {
  const [choice, choose] = useState(""),
    [offset, page] = useState(0);
  const hosts = useResource("/users/me/event-hosts", z.array(host), !admin);
  const id = choice || hosts.data?.[0]?.id;
  const rows = useResource(
    (admin
      ? "/admin/artists?"
      : "/users/me/artists?institution_id=" + id + "&") +
      "offset=" +
      offset,
    z.array(managed),
    admin || !!id,
  );
  const tags = useResource("/genres", z.array(genre));
  const save = useSave();
  if (rows.error || hosts.error || tags.error)
    return <p role="alert">Artist management unavailable.</p>;
  if (!admin && hosts.data?.length === 0)
    return <p>Organizer permission required.</p>;
  if (!rows.data || !tags.data) return <p role="status">Loading artists…</p>;
  function editor(a?: z.infer<typeof managed>) {
    return (
      <form
        key={a?.version || id}
        onSubmit={(e) => {
          e.preventDefault();
          const form = e.currentTarget,
            d = new FormData(form);
          save.mutate(
            {
              path: "/artists" + (a ? "/" + a.id : ""),
              method: a ? "PATCH" : "POST",
              body: {
                ...(a ? { version: a.version } : { institution_id: id }),
                name: d.get("name"),
                biography: d.get("biography"),
                artist_type: d.get("type"),
                genre_ids: d.getAll("genre"),
              },
            },
            { onSuccess: () => form.reset() },
          );
        }}
      >
        <label>
          Stage name
          <input
            required
            minLength={2}
            maxLength={120}
            name="name"
            defaultValue={a?.name}
          />
        </label>
        <label>
          Artist type
          <select name="type" defaultValue={a?.artist_type}>
            {options(types)}
          </select>
        </label>
        <label>
          Biography
          <textarea
            maxLength={3000}
            name="biography"
            defaultValue={a?.biography}
          />
        </label>
        <fieldset>
          <legend>Genres</legend>
          {tags.data?.map((g) => (
            <label key={g.id}>
              <input
                type="checkbox"
                name="genre"
                value={g.id}
                defaultChecked={a?.genres.some((t) => t.id === g.id)}
              />
              {g.name}
            </label>
          ))}
        </fieldset>
        <button>{a ? "Update profile" : "Create artist"}</button>
      </form>
    );
  }
  return (
    <section className="events">
      <h1>{admin ? "Artist review" : "Manage artists"}</h1>
      <Link href="/artists">Browse artists</Link>
      <p>Every profile or portrait change requires independent verification.</p>
      <Feedback save={save} />
      <fieldset disabled={save.isPending}>
        {!admin && (
          <>
            <label>
              Hosting institution
              <select
                onChange={(e) => {
                  choose(e.target.value);
                  page(0);
                }}
              >
                {hosts.data?.map((h) => (
                  <option key={h.id} value={h.id}>
                    {h.name}
                  </option>
                ))}
              </select>
            </label>
            {editor()}
          </>
        )}
        {!rows.data.length && <p>No profiles yet.</p>}
        {rows.data.map((a) => (
          <article key={a.id}>
            <Profile
              a={{ ...a, image: a.image && (admin || a.status === "verified") }}
              admin={admin}
            />
            <strong>{a.status}</strong>
            {a.status !== "archived" &&
              (admin ? (
                ["verified", "rejected", "archived"].map((status) => (
                  <button
                    key={status}
                    onClick={() =>
                      save.mutate({
                        path: "/artists/" + a.id + "/review",
                        method: "POST",
                        body: { version: a.version, status },
                      })
                    }
                  >
                    Mark {status}
                  </button>
                ))
              ) : (
                <>
                  <details>
                    <summary>Edit artist</summary>
                    {editor(a)}
                  </details>
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      save.mutate({
                        path:
                          "/artists/" + a.id + "/image?version=" + a.version,
                        method: "POST",
                        body: new FormData(e.currentTarget),
                      });
                    }}
                  >
                    <label>
                      Portrait
                      <input
                        type="file"
                        name="file"
                        accept="image/jpeg,image/png"
                        required
                      />
                    </label>
                    <button>Upload portrait</button>
                  </form>
                </>
              ))}
          </article>
        ))}
        <button disabled={!offset} onClick={() => page(offset - 100)}>
          Previous
        </button>
        <button
          disabled={rows.data.length !== 100}
          onClick={() => page(offset + 100)}
        >
          Next
        </button>
        {admin && (
          <details>
            <summary>Manage genres</summary>
            {[undefined, ...tags.data].map((g) => (
              <form
                key={g?.id || "new"}
                onSubmit={(e) => {
                  e.preventDefault();
                  const d = new FormData(e.currentTarget);
                  save.mutate({
                    path: "/genres" + (g ? "/" + g.id : ""),
                    method: g ? "PATCH" : "POST",
                    body: {
                      name: d.get("name"),
                      ...(g
                        ? { version: g.version, active: !d.has("archive") }
                        : {}),
                    },
                  });
                }}
              >
                <label>
                  Genre name
                  <input
                    name="name"
                    required
                    minLength={2}
                    defaultValue={g?.name}
                  />
                </label>
                {g && (
                  <label>
                    <input type="checkbox" name="archive" />
                    Archive
                  </label>
                )}
                <button>{g ? "Update genre" : "Add genre"}</button>
              </form>
            ))}
          </details>
        )}
      </fieldset>
    </section>
  );
}
