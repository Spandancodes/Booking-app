"use client";
import React, { useState } from "react";
import { z } from "zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useForm, useWatch } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { api, ApiError } from "@/services/api";
import {
  host,
  usePages,
  useResource,
  message,
  localTime,
  refreshEvents,
  eventSchema,
} from "./data";
import { localInput } from "./form-schema";
import { FilePreview, asset, restrictions } from "./program";

const config = z.object({
  id: z.uuid(),
  title: z.string(),
  version: z.number(),
  status: z.string(),
  parent: z.uuid().nullable(),
  venues: z.array(host),
  rights: z.array(z.string()),
  start_at: z.string(),
  end_at: z.string(),
  visibility: z.string(),
});
type Config = z.infer<typeof config>;
const slot = z.object({
  id: z.uuid(),
  title: z.string(),
  description: z.string().nullable(),
  schedule_type: z.string(),
  venue_id: z.string().nullable(),
  capacity: z.number().nullable(),
  meeting_url: z.string().nullable(),
  start_at: z.string(),
  end_at: z.string(),
  exclusive_venue_use: z.boolean(),
  status: z.string(),
  display_order: z.number(),
});
const assignment = z.object({
  id: z.uuid(),
  organizer_role: z.string(),
  membership_id: z.uuid(),
  revoked_at: z.string().nullable(),
});
const invite = z.object({
  id: z.uuid(),
  recipient: z.uuid(),
  status: z.string(),
  expires_at: z.string(),
});
const delegated = z.object({
  id: z.uuid(),
  title: z.string(),
  role: z.string(),
});
const link = (id: string) => "/organizer/events/" + id;
const fields = ["levels", "grades", "departments", "courses", "years"] as const;
const roles = ["lead", "coordinator", "schedule", "media"];
type Write = { path: string; method?: string; body?: unknown };
type Save = (w: Write) => void;
export function Assigned() {
  const q = usePages("/users/me/assigned-events", delegated);
  return (
    <>
      {q.error && <p role="alert">Assignments unavailable</p>}
      {q.data?.map((e) => (
        <Link key={e.id} href={link(e.id) + "/configure"}>
          {e.title} · {e.role}
        </Link>
      ))}
    </>
  );
}
export function Configure({ id }: { id: string }) {
  const q = useResource("/events/" + id + "/configuration", config);
  if (q.error) return <p role="alert">{message(q.error)}</p>;
  return q.data ? (
    <Panel key={id} initial={q.data} />
  ) : (
    <p role="status">Loading configuration…</p>
  );
}
export function interval(start: string, end: string, e: Config) {
  const a = new Date(start),
    b = new Date(end);
  if (!(Date.parse(e.start_at) <= +a && a < b && +b <= Date.parse(e.end_at)))
    throw new Error("Choose a positive interval inside the event dates.");
  // A skipped local hour during a DST change can normalize to a different time.
  if (
    [start, end].some(
      (value) =>
        localInput(value) !== (value.length === 16 ? value + ":00" : value),
    )
  )
    throw new Error("Choose a valid local time.");
  return { start_at: a.toISOString(), end_at: b.toISOString() };
}
type Times = {
  title: string;
  start: string;
  end: string;
  format: string;
  venue: string;
  exclusive: boolean;
  capacity: string;
  description: string;
  meeting: string;
  order: string;
  cancelled: boolean;
};
export function TimeForm({
  e,
  item,
  save,
  child = false,
}: {
  e: Config;
  item?: z.infer<typeof slot>;
  save: Save;
  child?: boolean;
}) {
  const {
    register,
    handleSubmit,
    control,
    setError,
    formState: { errors },
  } = useForm<Times>({
    defaultValues: {
      title: item?.title,
      start: localInput(item?.start_at || e.start_at),
      end: localInput(item?.end_at || e.end_at),
      format: item?.schedule_type || "online",
      venue: item?.venue_id || "",
      exclusive: item?.exclusive_venue_use,
      capacity: item?.capacity?.toString(),
      description: item?.description || "",
      meeting: item?.meeting_url || "",
      order: String(item?.display_order || 0),
      cancelled: item?.status === "cancelled",
    },
  });
  const format = useWatch({ control, name: "format" });
  const name = child ? "Sub-event" : "Session";
  return (
    <form
      onSubmit={handleSubmit((values) => {
        try {
          const base = {
            title: values.title,
            ...interval(values.start, values.end, e),
          };
          if (child)
            save({
              path: "/sub-events",
              body: { ...base, event_format: "online" },
            });
          else
            save({
              path: "/schedules" + (item ? "/" + item.id : ""),
              method: item ? "PATCH" : "POST",
              body: {
                ...base,
                version: e.version,
                description: values.description || null,
                schedule_type: values.format,
                venue_id: format === "online" ? null : values.venue,
                exclusive_venue_use: format !== "online" && !!values.exclusive,
                meeting_url:
                  format === "physical" ? null : values.meeting || null,
                display_order: +values.order,
                status: values.cancelled ? "cancelled" : "active",
                capacity: values.capacity ? +values.capacity : null,
              },
            });
        } catch (error) {
          setError("root", { message: (error as Error).message });
        }
      })}
    >
      <label>
        {name} title
        <input required maxLength={160} {...register("title")} />
      </label>
      <label>
        {name} start
        <input type="datetime-local" step="1" required {...register("start")} />
      </label>
      <label>
        {name} end
        <input type="datetime-local" step="1" required {...register("end")} />
      </label>
      {!child && (
        <>
          <label>
            Session format
            <select {...register("format")}>
              <option>online</option>
              <option>physical</option>
              <option>hybrid</option>
            </select>
          </label>
          {format !== "online" && (
            <>
              <label>
                Session venue
                <select required {...register("venue")}>
                  <option value="">Choose venue</option>
                  {e.venues.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Reserve exclusively
                <input type="checkbox" {...register("exclusive")} />
              </label>
            </>
          )}
          {format !== "physical" && (
            <label>
              Private meeting URL
              <input type="url" pattern="https://.*" {...register("meeting")} />
            </label>
          )}
          <label>
            Session capacity
            <input type="number" min="1" {...register("capacity")} />
          </label>
          <label>
            Session description
            <textarea {...register("description")} />
          </label>
          <label>
            Session order
            <input type="number" min="0" {...register("order")} />
          </label>
          {item && (
            <label>
              Cancel session
              <input type="checkbox" {...register("cancelled")} />
            </label>
          )}
        </>
      )}
      {errors.root && <p role="alert">{errors.root.message}</p>}
      <Button>
        {child ? "Create sub-event" : item ? "Update session" : "Add session"}
      </Button>
    </form>
  );
}

export function Panel({ initial }: { initial: Config }) {
  const [e, set] = useState(initial);
  const [search, find] = useState("");
  const [restricted, restrict] = useState<boolean>();
  const [error, fail] = useState("");
  const [reset, clear] = useState(0);
  const root = "/events/" + e.id;
  const can = (key: string) => e.rights.includes(key);
  const draft = e.status === "draft";
  const children = usePages(root + "/sub-events", eventSchema, can("children"));
  const sessions = usePages(root + "/schedules", slot, can("schedules"));
  const people = usePages(root + "/organizers", assignment, can("assign"));
  const candidates = useResource(
    root + "/candidates?q=" + encodeURIComponent(search),
    z.array(host),
    can("assign") && search.length >= 2,
  );
  const rules = useResource(
    root + "/eligibility",
    restrictions,
    can("eligibility"),
  );
  const institutions = usePages("/institutions", host, can("eligibility"));
  const files = usePages(root + "/media", asset, can("media"));
  const inviting = can("invitations") && e.visibility === "invitation_only";
  const invitations = usePages(root + "/invitations", invite, inviting);
  const client = useQueryClient();
  const write = useMutation({
    mutationFn: async ({ path, method = "POST", body }: Write) => {
      await api(root + path, method, body);
    },
    onSuccess: async () => {
      await refreshEvents(client);
      const latest = client.getQueryData<Config>([
        "events",
        root + "/configuration",
      ]);
      if (latest) set(latest);
      clear((i) => i + 1);
      restrict(undefined);
    },
  });
  const save: Save = (w) => {
    if (!write.isPending) {
      fail("");
      write.mutate(w);
    }
  };
  const problem = [
    children,
    sessions,
    people,
    candidates,
    rules,
    institutions,
    files,
    invitations,
  ].find((q) => q.error)?.error;
  const r = rules.data;
  const disabled = write.isPending;
  const version = e.version;
  const check = restricted ?? r?.restricted;
  return (
    <section className="events">
      <h1>{e.title} · Configuration</h1>
      <p>
        {e.status} · Version {version} · {localTime(e.start_at)} –{" "}
        {localTime(e.end_at)} (
        {Intl.DateTimeFormat().resolvedOptions().timeZone})
      </p>
      <p>
        Schedule, media and eligibility changes require a draft and renewed
        approval. Each sub-event is reviewed separately and depends on all
        ancestors for visibility.
      </p>
      {can("children") && (
        <div className="event-toolbar">
          <Link href={link(e.id) + "/preview"}>Back to preview</Link>
          {draft && (
            <Link href={link(e.id) + "/edit"}>
              Edit ages, consent and event details
            </Link>
          )}
          {e.parent && (
            <Link href={link(e.parent) + "/configure"}>Parent festival</Link>
          )}
        </div>
      )}
      {problem && <p role="alert">{message(problem)}</p>}
      {disabled ? (
        <p role="status">Saving…</p>
      ) : error || write.error ? (
        <p role="alert">
          {error ||
            (write.error instanceof ApiError && write.error.status === 409
              ? "Conflict. Check exclusive venue availability and the event version. Your entries are preserved."
              : message(write.error!))}{" "}
          <button onClick={() => location.reload()}>Discard and reload</button>
        </p>
      ) : write.isSuccess ? (
        <p role="status">Saved</p>
      ) : null}
      <fieldset disabled={disabled} key={reset}>
        {can("children") && (
          <article>
            <h2>Sub-events</h2>
            {children.data?.length === 0 && <p>No sub-events yet.</p>}
            {children.data?.map((c) => (
              <div key={c.id}>
                <Link href={link(c.id) + "/preview"}>{c.title}</Link> ·{" "}
                {c.status} ·{" "}
                <Link href={link(c.id) + "/configure"}>Configure child</Link>
              </div>
            ))}
            {!["completed", "cancelled"].includes(e.status) && (
              <TimeForm e={e} child save={save} />
            )}
          </article>
        )}
        {can("schedules") && (
          <article>
            <h2>Schedule</h2>
            {sessions.data?.length === 0 && <p>No sessions.</p>}
            {sessions.data?.map((s) => (
              <article key={s.id}>
                <strong>
                  {s.title} · {s.status}
                </strong>
                <p>
                  {localTime(s.start_at)} – {localTime(s.end_at)} ·{" "}
                  {s.schedule_type}{" "}
                  {e.venues.find((v) => v.id === s.venue_id)?.name}{" "}
                  {s.exclusive_venue_use ? "(exclusive)" : ""} · Capacity{" "}
                  {s.capacity ?? "unspecified"}
                </p>
                <p>
                  {s.description} {s.meeting_url}
                </p>
                {draft && (
                  <details>
                    <summary>Edit session</summary>
                    <TimeForm e={e} item={s} save={save} />
                    <Button
                      onClick={() =>
                        save({
                          path: "/schedules/" + s.id + "?version=" + version,
                          method: "DELETE",
                        })
                      }
                    >
                      Remove session
                    </Button>
                  </details>
                )}
              </article>
            ))}
            {draft && <TimeForm e={e} save={save} />}
          </article>
        )}
        {can("assign") && (
          <article>
            <h2>Organizers</h2>
            <label>
              Search active members
              <input
                value={search}
                onChange={(ev) => find(ev.target.value)}
                maxLength={60}
              />
            </label>
            <form
              onSubmit={(ev) => {
                ev.preventDefault();
                save({
                  path: "/organizers",
                  body: Object.fromEntries(new FormData(ev.currentTarget)),
                });
              }}
            >
              <label>
                Member
                <select aria-label="Member" name="membership_id" required>
                  <option value="">Choose member</option>
                  {candidates.data?.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Responsibility
                <select aria-label="Responsibility" name="organizer_role">
                  {roles.map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </label>
              <Button>Assign organizer</Button>
            </form>
            {people.data?.map((p) => (
              <div key={p.id}>
                Membership {p.membership_id} · {p.organizer_role}{" "}
                {p.revoked_at ? (
                  "revoked"
                ) : (
                  <>
                    <label>
                      Change responsibility
                      <select
                        defaultValue={p.organizer_role}
                        onChange={(ev) =>
                          save({
                            path: "/organizers/" + p.id,
                            method: "PATCH",
                            body: { organizer_role: ev.target.value },
                          })
                        }
                      >
                        {roles.map((x) => (
                          <option key={x}>{x}</option>
                        ))}
                      </select>
                    </label>
                    <Button
                      onClick={() =>
                        save({ path: "/organizers/" + p.id, method: "DELETE" })
                      }
                    >
                      Revoke assignment
                    </Button>
                  </>
                )}
              </div>
            ))}
          </article>
        )}
        {r && (
          <article>
            <h2>Eligibility</h2>
            <p>
              Age {r.minimum_age ?? "any"} – {r.maximum_age ?? "any"} · Guardian
              consent {r.guardian ? "required" : "not requested"}
            </p>
            <fieldset disabled={!draft}>
              <form
                onSubmit={(ev) => {
                  ev.preventDefault();
                  const f = new FormData(ev.currentTarget);
                  save({
                    path: "/eligibility",
                    method: "PUT",
                    body: {
                      version,
                      active: f.has("active"),
                      verified: f.has("verified"),
                      ...Object.fromEntries(
                        fields.map((k) => [
                          k,
                          String(f.get(k))
                            .split(",")
                            .map((x) => x.trim())
                            .filter(Boolean),
                        ]),
                      ),
                    },
                  });
                }}
              >
                <p>Enter comma-separated choices. Leave blank for any value.</p>
                {fields.map((k) => (
                  <label key={k}>
                    {k === "levels"
                      ? "Education levels (school, college, university)"
                      : k}
                    <input name={k} defaultValue={r[k].join(", ")} />
                  </label>
                ))}
                <label>
                  Active membership
                  <input
                    type="checkbox"
                    name="active"
                    defaultChecked={r.active}
                  />
                </label>
                <label>
                  Verified membership
                  <input
                    type="checkbox"
                    name="verified"
                    defaultChecked={r.verified}
                  />
                </label>
                {draft && <Button>Save eligibility</Button>}
              </form>
              <form
                onSubmit={(ev) => {
                  ev.preventDefault();
                  save({
                    path: "/allowed-institutions",
                    method: "PUT",
                    body: {
                      version,
                      restricted: !!check,
                      institutions: new FormData(ev.currentTarget).getAll(
                        "institution",
                      ),
                    },
                  });
                }}
              >
                <label>
                  Restrict institutions
                  <input
                    type="checkbox"
                    checked={!!check}
                    onChange={(ev) => restrict(ev.target.checked)}
                  />
                </label>
                {check && (
                  <>
                    <p>Empty selection admits nobody.</p>
                    {institutions.data?.map((i) => (
                      <label key={i.id}>
                        {i.name}
                        <input
                          type="checkbox"
                          name="institution"
                          value={i.id}
                          defaultChecked={r.institutions.includes(i.id)}
                        />
                      </label>
                    ))}
                  </>
                )}
                {draft && (
                  <Button disabled={!institutions.data}>
                    Save institutions
                  </Button>
                )}
              </form>
            </fieldset>
          </article>
        )}
        {can("media") && (
          <article>
            <h2>Media</h2>
            {files.data?.length === 0 && <p>No media.</p>}
            {files.data?.map((m) => (
              <article key={m.id}>
                <FilePreview path={root} item={m} />
                {draft && (
                  <>
                    <form
                      onSubmit={(ev) => {
                        ev.preventDefault();
                        save({
                          path: "/media/" + m.id,
                          method: "PATCH",
                          body: {
                            version,
                            display_order: Number(
                              new FormData(ev.currentTarget).get("order"),
                            ),
                          },
                        });
                      }}
                    >
                      <label>
                        Display order
                        <input
                          type="number"
                          min="0"
                          defaultValue={m.display_order}
                          name="order"
                        />
                      </label>
                      <Button>Update order</Button>
                    </form>
                    <Button
                      onClick={() =>
                        save({
                          path: "/media/" + m.id + "?version=" + version,
                          method: "DELETE",
                        })
                      }
                    >
                      Delete {m.media_type}
                    </Button>
                  </>
                )}
              </article>
            ))}
            {draft && (
              <form
                onSubmit={(ev) => {
                  ev.preventDefault();
                  const f = new FormData(ev.currentTarget);
                  const file = f.get("file") as File;
                  const kind = f.get("kind");
                  const replace = f.get("replace");
                  if (
                    !file.size ||
                    file.size > 5242880 ||
                    !(kind === "brochure"
                      ? file.type === "application/pdf"
                      : ["image/png", "image/jpeg"].includes(file.type))
                  ) {
                    fail("Choose a matching JPEG, PNG or PDF up to 5 MiB.");
                    return;
                  }
                  const body = new FormData();
                  body.append("file", file);
                  save({
                    path:
                      "/media?version=" +
                      version +
                      "&kind=" +
                      kind +
                      (replace ? "&replace=" + replace : ""),
                    body,
                  });
                }}
              >
                <label>
                  Media type
                  <select name="kind">
                    {["poster", "banner", "gallery", "brochure"].map((k) => (
                      <option key={k}>{k}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Replace
                  <select name="replace">
                    <option value="">Add new</option>
                    {files.data?.map((m, i) => (
                      <option key={m.id} value={m.id}>
                        {i + 1} · {m.media_type}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Choose file
                  <input
                    type="file"
                    name="file"
                    accept="image/jpeg,image/png,application/pdf"
                    required
                  />
                </label>
                <Button>Upload file</Button>
              </form>
            )}
          </article>
        )}
        {inviting && (
          <article>
            <h2>Invitations</h2>
            {e.status === "published" ? (
              <form
                onSubmit={(ev) => {
                  ev.preventDefault();
                  save({
                    path: "/invitations",
                    body: {
                      email: new FormData(ev.currentTarget).get("email"),
                    },
                  });
                }}
              >
                <label>
                  Recipient email
                  <input required name="email" type="email" />
                </label>
                <Button>Send invitation</Button>
              </form>
            ) : (
              <p>Publish before inviting.</p>
            )}
            {invitations.data?.map((i) => (
              <p key={i.id}>
                {i.recipient} · {i.status} · {localTime(i.expires_at)}{" "}
                {["pending", "accepted"].includes(i.status) && (
                  <Button
                    onClick={() =>
                      save({ path: "/invitations/" + i.id + "/revoke" })
                    }
                  >
                    Revoke invitation
                  </Button>
                )}
              </p>
            ))}
          </article>
        )}
      </fieldset>
    </section>
  );
}
