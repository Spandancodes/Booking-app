import { z } from "zod";
import { api, ApiError } from "@/services/api";
import { useQuery, type QueryClient } from "@tanstack/react-query";

export const statuses = [
  "draft",
  "pending_approval",
  "approved",
  "rejected",
  "published",
  "cancelled",
  "completed",
] as const;
export const commands = [
  "submit",
  "approve",
  "reject",
  "revise",
  "publish",
  "cancel",
  "complete",
] as const;
export type Command = (typeof commands)[number];
export const host = z.object({ id: z.uuid(), name: z.string() });
export const venue = host.extend({
  address: z.string().nullable(),
  capacity: z.number().nullable(),
});
export const category = host.extend({ slug: z.string() });
const timestamp = z.iso.datetime({ offset: true });
const numeric = z.number().nullable();
export const eventSchema = z.object({
  id: z.uuid(),
  institution_id: z.uuid(),
  title: z.string(),
  slug: z.string(),
  description: z.string().nullable(),
  short_description: z.string().nullable(),
  rules: z.string().nullable(),
  event_format: z.enum(["physical", "hybrid", "online"]),
  visibility: z.enum([
    "private",
    "public",
    "institution_only",
    "invitation_only",
  ]),
  start_at: timestamp,
  end_at: timestamp,
  registration_opens_at: timestamp.nullable(),
  registration_closes_at: timestamp.nullable(),
  capacity: numeric,
  minimum_age: numeric,
  maximum_age: numeric,
  registration_mode: z.enum(["team", "individual"]),
  minimum_team_size: numeric,
  maximum_team_size: numeric,
  guardian_consent_required: z.boolean(),
  venue_id: z.uuid().nullable(),
  category_ids: z.array(z.uuid()),
  version: z.number().int().positive(),
  status: z.enum(statuses),
  updated_at: timestamp,
  cancellation_reason: z.string().nullable(),
});
export type Managed = z.infer<typeof eventSchema>;
export const workspace = z.object({
  event: eventSchema,
  actions: z.array(z.enum(commands)),
  institution: z.string(),
  categories: z.array(z.string()),
  venue: venue.nullable(),
});
export type Workspace = z.infer<typeof workspace>;
export const review = z.object({
  id: z.uuid(),
  event_version: z.number(),
  status: z.enum(["pending", "approved", "rejected"]),
  submitted_at: timestamp,
  reviewed_at: timestamp.nullable(),
  remarks: z.string().nullable(),
  rejection_reason: z.string().nullable(),
});
export const published = z.object({
  key: z.string(),
  title: z.string(),
  institution: z.string(),
  categories: z.array(z.string()),
  event_format: z.string(),
  venue: z.string().nullable(),
  short_description: z.string(),
  description: z.string(),
  start_at: timestamp,
  end_at: timestamp,
  rules: z.string().nullable(),
});
export type PublicEvent = z.infer<typeof published>;

export async function request<T>(
  path: string,
  schema: z.ZodType<T>,
  method = "GET",
  body?: unknown,
) {
  const result = schema.safeParse(await api<unknown>(path, method, body));
  if (!result.success)
    throw new Error("Unexpected event response. Reload and try again.");
  return result.data;
}
export function useResource<T>(
  path: string,
  schema: z.ZodType<T>,
  enabled = true,
) {
  return useQuery({
    queryKey: ["events", path],
    queryFn: () => request(path, schema),
    enabled,
    staleTime: 0,
  });
}
// Catalog and personal summaries can span multiple bounded API pages.
export function usePages<T>(
  path: string,
  schema: z.ZodType<T>,
  enabled = true,
) {
  return useQuery({
    queryKey: ["events", "all", path],
    enabled,
    staleTime: 0,
    queryFn: async () => {
      const rows: T[] = [];
      while (true) {
        const page = await request(
          path + "?limit=100&offset=" + rows.length,
          z.array(schema),
        );
        rows.push(...page);
        if (page.length < 100) return rows;
      }
    },
  });
}
export function refreshEvents(client: QueryClient) {
  return client.invalidateQueries({ queryKey: ["events"] });
}
export function message(error: Error) {
  if (error instanceof ApiError && error.status === 409)
    return error.message + " Reload the latest version before trying again.";
  if (
    error instanceof ApiError &&
    (error.status === 403 || error.status === 404)
  )
    return "This event is unavailable or you do not have permission.";
  return error instanceof TypeError
    ? "Could not reach the server. Check your connection."
    : error.message;
}
export function localTime(value: string) {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}
export const label = (s: string) => s.replaceAll("_", " ");
