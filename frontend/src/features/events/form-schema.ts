import { z } from "zod";
import type { Managed } from "./data";

// datetime-local has no offset. Use the browser's own offset for the selected
// date, which can differ from today's offset across daylight saving changes.
export function localInput(iso?: string | null) {
  if (!iso) return "";
  const d = new Date(iso);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 19);
}
const date = z
  .string()
  .refine(
    (s) =>
      Number.isFinite(Date.parse(s)) &&
      localInput(s) === (s.length === 16 ? s + ":00" : s),
    "Choose a valid local time",
  );
const optionalDate = z.union([z.literal(""), date]);
const number = (min: number, max = 2147483647) =>
  z
    .string()
    .refine(
      (s) => !s || (/^\d+$/.test(s) && Number(s) >= min && Number(s) <= max),
      "Enter a whole number within the allowed range",
    );
export const draftSchema = z
  .object({
    institution_id: z.uuid("Choose a host"),
    title: z.string().trim().min(1, "Enter a title").max(180),
    slug: z
      .string()
      .max(180)
      .regex(
        /^$|^[a-z0-9]+(?:-[a-z0-9]+)*$/,
        "Use lowercase words separated by hyphens",
      ),
    short_description: z.string().max(300),
    description: z.string().max(20000),
    rules: z.string().max(10000),
    category_ids: z.array(z.uuid()).max(50),
    venue_id: z.union([z.uuid(), z.literal("")]),
    event_format: z.enum(["physical", "online", "hybrid"]),
    visibility: z.enum([
      "private",
      "public",
      "institution_only",
      "invitation_only",
    ]),
    start_at: date,
    end_at: date,
    registration_opens_at: optionalDate,
    registration_closes_at: optionalDate,
    capacity: number(1),
    minimum_age: number(0, 120),
    maximum_age: number(0, 120),
    registration_mode: z.enum(["individual", "team"]),
    minimum_team_size: number(2),
    maximum_team_size: number(2),
    guardian_consent_required: z.boolean(),
  })
  .superRefine((v, c) => {
    const error = (name: keyof typeof v, message: string) =>
      c.addIssue({ code: "custom", path: [name], message });
    if (Date.parse(v.end_at) <= Date.parse(v.start_at))
      error("end_at", "End must follow start");
    if (
      v.registration_opens_at &&
      (!v.registration_closes_at ||
        Date.parse(v.registration_opens_at) >=
          Date.parse(v.registration_closes_at))
    )
      error("registration_closes_at", "Choose a deadline after opening");
    if (Date.parse(v.registration_closes_at) > Date.parse(v.start_at))
      error("registration_closes_at", "Deadline cannot follow the event start");
    if (v.minimum_age && v.maximum_age && +v.minimum_age > +v.maximum_age)
      error("maximum_age", "Check the age range");
    if (
      v.registration_mode === "team" &&
      (!v.minimum_team_size ||
        !v.maximum_team_size ||
        +v.minimum_team_size > +v.maximum_team_size ||
        (v.capacity && +v.maximum_team_size > +v.capacity))
    )
      error("maximum_team_size", "Choose team limits within capacity");
  });
export type Draft = z.infer<typeof draftSchema>;
export const defaults = (e?: Managed): Draft => ({
  institution_id: e?.institution_id ?? "",
  title: e?.title ?? "",
  slug: e?.slug ?? "",
  short_description: e?.short_description ?? "",
  description: e?.description ?? "",
  rules: e?.rules ?? "",
  category_ids: e?.category_ids ?? [],
  event_format: e?.event_format ?? "physical",
  venue_id: e?.venue_id ?? "",
  visibility: e?.visibility ?? "private",
  start_at: localInput(e?.start_at),
  end_at: localInput(e?.end_at),
  registration_opens_at: localInput(e?.registration_opens_at),
  registration_closes_at: localInput(e?.registration_closes_at),
  registration_mode: e?.registration_mode ?? "individual",
  guardian_consent_required: e?.guardian_consent_required ?? false,
  capacity: String(e?.capacity ?? ""),
  minimum_age: String(e?.minimum_age ?? ""),
  maximum_age: String(e?.maximum_age ?? ""),
  minimum_team_size: String(e?.minimum_team_size ?? ""),
  maximum_team_size: String(e?.maximum_team_size ?? ""),
});
export function payload(v: Draft, e?: Managed) {
  const { institution_id, ...rest } = v;
  if (!institution_id) throw new Error("Choose a host");
  const num = (s: string) => (s ? Number(s) : null);
  const iso = (s: string, original?: string | null) =>
    s === localInput(original) && original
      ? original
      : s
        ? new Date(s).toISOString()
        : null;
  return {
    ...rest,
    slug: v.slug || null,
    venue_id: v.event_format === "online" ? null : v.venue_id || null,
    start_at: iso(v.start_at, e?.start_at),
    end_at: iso(v.end_at, e?.end_at),
    registration_opens_at: iso(
      v.registration_opens_at,
      e?.registration_opens_at,
    ),
    registration_closes_at: iso(
      v.registration_closes_at,
      e?.registration_closes_at,
    ),
    capacity: num(v.capacity),
    minimum_age: num(v.minimum_age),
    maximum_age: num(v.maximum_age),
    minimum_team_size:
      v.registration_mode === "team" ? num(v.minimum_team_size) : null,
    maximum_team_size:
      v.registration_mode === "team" ? num(v.maximum_team_size) : null,
    ...(e ? { version: e.version } : {}),
  };
}
