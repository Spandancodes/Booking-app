"use client";
import React, { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { zodResolver } from "@hookform/resolvers/zod";
import { ApiError } from "@/services/api";
import { useRouter } from "next/navigation";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import {
  category,
  eventSchema,
  host,
  message,
  refreshEvents,
  request,
  usePages,
  useResource,
  venue,
  workspace,
  type Managed,
} from "./data";
import { defaults, draftSchema, payload, type Draft } from "./form-schema";

export function Edit({ id }: { id: string }) {
  const q = useResource("/events/" + id + "/workspace", workspace);
  if (q.error) return <p role="alert">{message(q.error)}</p>;
  if (!q.data) return <p role="status">Loading draft…</p>;
  if (q.data.event.status !== "draft")
    return (
      <p role="alert">
        Only drafts can be edited. Return to the preview for revision options.
      </p>
    );
  return <Editor initial={q.data.event} />;
}

export function Editor({ initial }: { initial?: Managed }) {
  // Freeze the editor's base version. A background refetch must never silently
  // attach a newer version to text entered against an older draft.
  const [base] = useState(initial);
  const [step, setStep] = useState(1);
  const router = useRouter();
  const client = useQueryClient();
  const {
    register,
    control,
    setValue,
    handleSubmit,
    trigger,
    formState: { errors, isSubmitting },
  } = useForm<Draft>({
    resolver: zodResolver(draftSchema),
    defaultValues: defaults(base),
  });
  const [institution, format, mode] = useWatch({
    control,
    name: ["institution_id", "event_format", "registration_mode"],
  });
  const hosts = useResource("/users/me/event-hosts", z.array(host));
  const cats = usePages("/categories", category);
  const venues = usePages(
    "/institutions/" + institution + "/venues",
    venue,
    !!institution && format !== "online",
  );
  const save = useMutation({
    mutationFn: (v: Draft) =>
      request(
        base
          ? "/events/" + base.id
          : "/institutions/" + v.institution_id + "/events",
        eventSchema,
        base ? "PUT" : "POST",
        payload(v, base),
      ),
    onSuccess: async (row) => {
      await refreshEvents(client);
      router.push("/organizer/events/" + row.id + "/preview");
    },
  });
  const issue = hosts.error || cats.error;
  if (issue) return <p role="alert">{message(issue)}</p>;
  if (!hosts.data || !cats.data) return <p role="status">Loading editor…</p>;
  if (!hosts.data.length)
    return (
      <p role="alert">
        An active organizer or administrator membership is required.
      </p>
    );
  const busy = save.isPending || save.isSuccess || isSubmitting;
  const next = async () => {
    if (
      await trigger([
        "title",
        "institution_id",
        "slug",
        "description",
        "short_description",
        "start_at",
        "end_at",
      ])
    )
      setStep(2);
  };
  const field = (name: keyof Draft, text: string, type = "text") => (
    <label>
      {text}
      <input
        type={type}
        step={type === "datetime-local" ? 1 : undefined}
        {...register(name)}
      />
    </label>
  );
  return (
    <section className="events">
      <h1>{base ? "Edit draft" : "Create event"}</h1>
      <p>
        Step {step} of 2 · Times in{" "}
        {Intl.DateTimeFormat().resolvedOptions().timeZone}
      </p>
      <form
        noValidate
        onSubmit={
          step === 1
            ? (e) => {
                e.preventDefault();
                void next();
              }
            : handleSubmit((v) => save.mutate(v))
        }
      >
        <fieldset hidden={step !== 1}>
          <legend>Event details</legend>
          <label>
            Hosting institution
            <select
              {...register("institution_id", {
                onChange: () => setValue("venue_id", ""),
              })}
              disabled={!!base}
            >
              <option value="">Choose institution</option>
              {hosts.data.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.name}
                </option>
              ))}
            </select>
          </label>
          {field("title", "Title")}
          {field("slug", "Slug (optional)")}
          {field("short_description", "Short description")}
          <label>
            Full description
            <textarea rows={4} {...register("description")} />
          </label>
          <fieldset>
            <legend>Categories</legend>
            <div className="event-checks">
              {cats.data.map((c) => (
                <label key={c.id}>
                  <input
                    type="checkbox"
                    value={c.id}
                    {...register("category_ids")}
                  />
                  {c.name}
                </label>
              ))}
            </div>
          </fieldset>
          <div className="event-grid">
            {field("start_at", "Start time", "datetime-local")}
            {field("end_at", "End time", "datetime-local")}
          </div>
          <Button type="button" onClick={next}>
            Next
          </Button>
        </fieldset>
        <fieldset hidden={step !== 2}>
          <legend>Format and requirements</legend>
          <label>
            Event format
            <select {...register("event_format")}>
              <option value="physical">Physical</option>
              <option value="hybrid">Hybrid</option>
              <option value="online">Online</option>
            </select>
          </label>
          {format !== "online" && (
            <>
              <label>
                Venue
                <select {...register("venue_id")}>
                  <option value="">Choose later</option>
                  {venues.data?.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.name}
                      {v.capacity ? " · " + v.capacity + " seats" : ""}
                    </option>
                  ))}
                </select>
              </label>
              {venues.error && <p role="alert">{message(venues.error)}</p>}
              {venues.isFetching && <p role="status">Loading venues…</p>}
            </>
          )}
          <label>
            Visibility
            <select {...register("visibility")}>
              <option value="private">Private</option>
              <option value="public">Public</option>
              <option value="institution_only">Institution only</option>
              <option value="invitation_only">Invitation only</option>
            </select>
          </label>
          {field("capacity", "Capacity", "number")}
          <div className="event-grid">
            {field("minimum_age", "Minimum age", "number")}
            {field("maximum_age", "Maximum age", "number")}
          </div>
          <label className="event-check">
            <input type="checkbox" {...register("guardian_consent_required")} />
            Guardian consent required
          </label>
          <p>
            Configuration only. Registration and consent collection are
            unavailable.
          </p>
          <label>
            Registration mode
            <select
              {...register("registration_mode", {
                onChange: (e) => {
                  if (e.target.value === "individual") {
                    setValue("minimum_team_size", "");
                    setValue("maximum_team_size", "");
                  }
                },
              })}
            >
              <option value="individual">Individual</option>
              <option value="team">Team</option>
            </select>
          </label>
          {mode === "team" && (
            <div className="event-grid">
              {field("minimum_team_size", "Minimum team size", "number")}
              {field("maximum_team_size", "Maximum team size", "number")}
            </div>
          )}
          <div className="event-grid">
            {field(
              "registration_opens_at",
              "Registration opens",
              "datetime-local",
            )}
            {field(
              "registration_closes_at",
              "Registration closes",
              "datetime-local",
            )}
          </div>
          <label>
            Rules
            <textarea {...register("rules")} />
          </label>
          <div className="event-toolbar">
            <Button
              variant="outline"
              disabled={busy}
              type="button"
              onClick={() => setStep(1)}
            >
              Back
            </Button>
            <Button type="submit" disabled={busy}>
              {busy ? "Saving…" : "Save draft"}
            </Button>
          </div>
        </fieldset>
        {Object.entries(errors).map(([key, error]) => (
          <p role="alert" key={key}>
            {key.replaceAll("_", " ")} · {error.message}
          </p>
        ))}
        {save.error && (
          <p role="alert">
            {!base &&
            save.error instanceof ApiError &&
            save.error.status === 409
              ? "Draft conflict. Check the host and choose a unique slug on step 1."
              : message(save.error)}
          </p>
        )}
        {base &&
          save.error instanceof ApiError &&
          save.error.status === 409 && (
            <Button
              variant="outline"
              type="button"
              onClick={() => window.location.reload()}
            >
              Discard unsaved edits and reload
            </Button>
          )}
      </form>
    </section>
  );
}
