"use client";
import { Assigned } from "./configure";
import React, { useState } from "react";
import Link from "next/link";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import {
  eventSchema,
  host,
  label,
  localTime,
  message,
  refreshEvents,
  request,
  review,
  statuses,
  usePages,
  useResource,
  workspace,
  type Command,
  type Managed,
  type Workspace,
} from "./data";

export function Organizer({ list = false }: { list?: boolean }) {
  const hosts = useResource("/users/me/event-hosts", z.array(host));
  const q = usePages(
    "/users/me/organized-events",
    eventSchema,
    !!hosts.data?.length,
  );
  const manageable = usePages(
    "/events",
    eventSchema,
    list && !!hosts.data?.length,
  );
  const [status, setStatus] = useState("");
  const problem = hosts.error || q.error;
  if (problem) return <p role="alert">{message(problem)}</p>;
  if (hosts.data?.length === 0)
    return (
      <section className="events">
        <Assigned />
        <p>
          An active organizer or administrator membership is required to create
          events.
        </p>
      </section>
    );
  if (!q.data) return <p role="status">Loading your events…</p>;
  const rows = [...q.data].sort(
    (a, b) => Date.parse(b.updated_at) - Date.parse(a.updated_at),
  );
  const visible = list
    ? rows.filter((e) => !status || e.status === status)
    : rows.slice(0, 5);
  return (
    <section className="events">
      <Assigned />
      <h1>{list ? "My events" : "Organizer dashboard"}</h1>
      <div className="event-toolbar">
        <Button asChild>
          <Link href="/organizer/events/create">Create event</Link>
        </Button>
        <Link href="/organizer/artists">Manage artists</Link>
        <Link href={list ? "/organizer" : "/organizer/events"}>
          {list ? "Organizer dashboard" : "View all events"}
        </Link>
      </div>
      {list ? (
        <label>
          Filter by status
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All statuses</option>
            {statuses.map((s) => (
              <option key={s} value={s}>
                {label(s)}
              </option>
            ))}
          </select>
        </label>
      ) : (
        <>
          <dl className="event-counts">
            {["total", ...statuses].map((s) => (
              <div key={s}>
                <dt>{label(s)}</dt>
                <dd>
                  {s === "total"
                    ? rows.length
                    : rows.filter((e) => e.status === s).length}
                </dd>
              </div>
            ))}
          </dl>
          <h2>Recent activity</h2>
        </>
      )}
      {list && manageable.error && (
        <p role="alert">{message(manageable.error)}</p>
      )}
      {list &&
        manageable.data?.some((m) => !rows.some((own) => own.id === m.id)) && (
          <details>
            <summary>Other institution events you manage</summary>
            {manageable.data
              .filter((m) => !rows.some((own) => own.id === m.id))
              .map((m) => (
                <article key={m.id}>
                  <Link href={"/organizer/events/" + m.id + "/preview"}>
                    {m.title}
                  </Link>
                  <Link href={"/organizer/events/" + m.id + "/configure"}>
                    Manage configuration
                  </Link>
                </article>
              ))}
          </details>
        )}
      {!visible.length && <p>No events to display.</p>}
      {visible.map((e) => (
        <article key={e.id}>
          <h2>
            <Link href={"/organizer/events/" + e.id + "/preview"}>
              {e.title}
            </Link>
          </h2>
          <p>
            {label(e.status)} · Updated {localTime(e.updated_at)}
          </p>
          <p>Starts {localTime(e.start_at)}</p>
        </article>
      ))}
    </section>
  );
}

export function Queue() {
  const [selected, setSelected] = useState("");
  const hosts = useResource("/users/me/event-hosts?review=true", z.array(host));
  const id = selected || hosts.data?.[0]?.id;
  const rows = usePages(
    "/institutions/" + id + "/event-approvals",
    eventSchema,
    !!id,
  );
  if (hosts.error) return <p role="alert">{message(hosts.error)}</p>;
  if (!hosts.data) return <p role="status">Loading institutions…</p>;
  if (!hosts.data.length)
    return <p role="alert">You do not have permission to review events.</p>;
  return (
    <section className="events">
      <h1>Event approvals</h1>
      <label>
        Review institution
        <select value={id} onChange={(e) => setSelected(e.target.value)}>
          {hosts.data.map((h) => (
            <option key={h.id} value={h.id}>
              {h.name}
            </option>
          ))}
        </select>
      </label>
      {rows.error ? (
        <p role="alert">{message(rows.error)}</p>
      ) : rows.isPending ? (
        <p role="status">Loading submissions…</p>
      ) : !rows.data.length ? (
        <p>No pending submissions.</p>
      ) : (
        rows.data.map((e) => (
          <article key={e.id}>
            <h2>
              <Link href={"/institution/events/" + e.id + "/review"}>
                {e.title}
              </Link>
            </h2>
            Version {e.version} · {localTime(e.start_at)}
          </article>
        ))
      )}
    </section>
  );
}

const titles: Record<Command, string> = {
  submit: "Submit for approval",
  approve: "Approve event",
  reject: "Reject event",
  publish: "Publish event",
  revise: "Return to draft",
  complete: "Complete event",
  cancel: "Cancel event",
};
export function Actions({
  event,
  actions,
}: {
  event: Managed;
  actions: Command[];
}) {
  const [reason, setReason] = useState("");
  const [remarks, setRemarks] = useState("");
  const [required, setRequired] = useState(false);
  const client = useQueryClient();
  const mutation = useMutation({
    mutationFn: (action: Command) => {
      const extra =
        action === "reject"
          ? { rejection_reason: reason.trim(), remarks }
          : action === "cancel"
            ? { cancellation_reason: reason.trim() }
            : action === "approve"
              ? { remarks }
              : {};
      return request(
        "/events/" + event.id + "/" + action,
        eventSchema,
        "POST",
        { version: event.version, ...extra },
      );
    },
    onSuccess: () => refreshEvents(client),
  });
  const run = (action: Command) => {
    if (mutation.isPending) return;
    if ((action === "reject" || action === "cancel") && !reason.trim()) {
      setRequired(true);
      return;
    }
    mutation.mutate(action);
  };
  return (
    <div className="event-actions">
      {event.status === "draft" && (
        <Link href={"/organizer/events/" + event.id + "/edit"}>Edit draft</Link>
      )}
      {actions.includes("approve") && (
        <label>
          Review remarks (optional)
          <textarea
            maxLength={2000}
            value={remarks}
            onChange={(e) => setRemarks(e.target.value)}
          />
        </label>
      )}
      {(actions.includes("cancel") || actions.includes("reject")) && (
        <label>
          {actions.includes("reject")
            ? "Rejection reason"
            : "Cancellation reason"}
          <textarea
            maxLength={2000}
            value={reason}
            onChange={(e) => {
              setRequired(false);
              setReason(e.target.value);
            }}
          />
        </label>
      )}
      {required && <p role="alert">Enter a reason first.</p>}
      <div className="event-toolbar">
        {actions.map((action) => (
          <Button
            key={action}
            type="button"
            variant={
              ["cancel", "reject", "revise"].includes(action)
                ? "outline"
                : "default"
            }
            disabled={mutation.isPending}
            onClick={() => run(action)}
          >
            {titles[action]}
          </Button>
        ))}
      </div>
      {mutation.isPending && <p role="status">Saving…</p>}
      {mutation.error && (
        <div role="alert">
          {message(mutation.error)}{" "}
          <button type="button" onClick={() => refreshEvents(client)}>
            Reload event
          </button>
        </div>
      )}
    </div>
  );
}

export function Preview({ data }: { data: Workspace }) {
  const e = data.event;
  return (
    <>
      <h1>{e.title}</h1>
      <p className="event-state">
        {label(e.status)} · Version {e.version}
      </p>
      <p>
        {data.institution} · {label(e.visibility)} · {e.event_format}
      </p>
      <p>
        {localTime(e.start_at)} – {localTime(e.end_at)} (
        {Intl.DateTimeFormat().resolvedOptions().timeZone})
      </p>
      <p>{data.categories.join(" · ") || "No categories selected"}</p>
      <h2>Overview</h2>
      <p>{e.short_description || "No summary yet"}</p>
      <p className="whitespace-pre-wrap">
        {e.description || "No description yet"}
      </p>
      <dl className="event-facts">
        <dt>Slug</dt>
        <dd>{e.slug}</dd>
        <dt>Venue</dt>
        <dd>
          {data.venue
            ? [
                data.venue.name,
                data.venue.address,
                data.venue.capacity && data.venue.capacity + " seats",
              ]
                .filter(Boolean)
                .join(" · ")
            : "—"}
        </dd>
        <dt>Capacity</dt>
        <dd>{e.capacity ?? "Unspecified"}</dd>
        <dt>Age range</dt>
        <dd>
          {e.minimum_age ?? "Any"} – {e.maximum_age ?? "Any"}
        </dd>
        <dt>Guardian consent</dt>
        <dd>{e.guardian_consent_required ? "Required" : "Not specified"}</dd>
        <dt>Registration mode</dt>
        <dd>
          {e.registration_mode}
          {e.registration_mode === "team" &&
            " · " +
              e.minimum_team_size +
              "–" +
              e.maximum_team_size +
              " members"}
        </dd>
        <dt>Registration window</dt>
        <dd>
          {e.registration_opens_at ? localTime(e.registration_opens_at) : "—"} –{" "}
          {e.registration_closes_at ? localTime(e.registration_closes_at) : "—"}
        </dd>
        <dt>Rules</dt>
        <dd>{e.rules || "—"}</dd>
        {e.cancellation_reason && (
          <>
            <dt>Cancellation reason</dt>
            <dd>{e.cancellation_reason}</dd>
          </>
        )}
      </dl>
    </>
  );
}

export function EventWorkspace({
  id,
  reviewing = false,
}: {
  id: string;
  reviewing?: boolean;
}) {
  const access = useResource(
    "/users/me/event-hosts?review=true",
    z.array(host),
    reviewing,
  );
  const q = useResource("/events/" + id + "/workspace", workspace);
  const history = usePages(
    "/events/" + id + "/approval-history",
    review,
    !!q.data,
  );
  const problem = q.error || access.error;
  if (problem) return <p role="alert">{message(problem)}</p>;
  if (!q.data || (reviewing && !access.data))
    return <p role="status">Loading event…</p>;
  const data = q.data;
  if (
    reviewing &&
    !access.data?.some((h) => h.id === data.event.institution_id)
  )
    return <p role="alert">You do not have permission to review this event.</p>;
  return (
    <section className="events">
      <div className="event-toolbar">
        <Link
          href={
            reviewing ? "/institution/events/approvals" : "/organizer/events"
          }
        >
          {reviewing ? "Approval queue" : "My events"}
        </Link>
        <Button
          variant="outline"
          onClick={() => {
            void q.refetch();
            void history.refetch();
          }}
        >
          Refresh status
        </Button>
      </div>
      <Preview data={data} />
      <Link href={"/organizer/events/" + id + "/lineup"}>
        Lineup and program
      </Link>
      <Link href={"/organizer/events/" + id + "/configure"}>
        Event configuration
      </Link>
      <Actions
        key={data.event.version}
        event={data.event}
        actions={data.actions}
      />
      <h2>Approval history</h2>
      {history.error ? (
        <p role="alert">{message(history.error)}</p>
      ) : history.isPending ? (
        <p role="status">Loading history…</p>
      ) : !history.data.length ? (
        <p>No submissions yet.</p>
      ) : (
        history.data.map((r) => (
          <article key={r.id}>
            <strong>
              Version {r.event_version} · {r.status}
            </strong>
            <p>Submitted {localTime(r.submitted_at)}</p>
            {r.reviewed_at && <p>Reviewed {localTime(r.reviewed_at)}</p>}
            <p>{r.rejection_reason}</p>
            <p>{r.remarks}</p>
          </article>
        ))
      )}
    </section>
  );
}
