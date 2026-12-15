import React from "react";
import { it, expect, vi, afterEach } from "vitest";
import {
  cleanup,
  render,
  screen,
  fireEvent,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { defaults, draftSchema, localInput, payload } from "./form-schema";
import { eventSchema, refreshEvents } from "./data";
import { Editor } from "./editor";
import { Actions, Preview, Queue } from "./management";
import { Discovery } from "./discovery";

const { push } = vi.hoisted(() => ({ push: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
const id = "7d446789-2092-4386-9df4-36bd0e7f6fa2";
const draft = {
  ...defaults(),
  title: "Forum",
  institution_id: id,
  start_at: "2032-01-01T10:00",
  end_at: "2032-01-01T11:00",
};
const event = eventSchema.parse({
  ...payload(draft),
  id,
  slug: "forum",
  institution_id: id,
  version: 2,
  status: "pending_approval",
  updated_at: "2031-01-01T00:00:00Z",
  cancellation_reason: null,
});
function mount(element: React.ReactNode) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(<QueryClientProvider client={client}>{element}</QueryClientProvider>);
  return client;
}
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});
it("preserves local instants and rejects invalid ranges and late deadlines", () => {
  expect(localInput(payload(draft).start_at)).toEqual(draft.start_at + ":00");
  expect(
    draftSchema.safeParse({ ...draft, registration_closes_at: draft.start_at })
      .success,
  ).toBe(true);
  for (const invalid of [
    { end_at: draft.start_at },
    { registration_closes_at: draft.end_at },
    { minimum_age: "16", maximum_age: "12" },
    { registration_mode: "team" },
    { title: "  " },
  ]) {
    expect(draftSchema.safeParse({ ...draft, ...invalid }).success).toBe(false);
  }
});
it("navigates steps and sends the selected category, omitting inactive team and venue fields", async () => {
  const calls: RequestInit[] = [];
  const fetch = vi.fn(async (path: string, opts: RequestInit) => {
    if (opts.method === "POST") {
      calls.push(opts);
      return Response.json(event);
    }
    if (path.includes("/venues")) return Response.json([]);
    if (path.includes("/categories"))
      return Response.json([
        { name: "Debates", slug: "debates", id },
        {
          name: "Music",
          slug: "music",
          id: "3b72f0ba-bf1c-4350-9eb1-58221743cc02",
        },
      ]);
    return Response.json([{ name: "College", id }]);
  });
  vi.stubGlobal("fetch", fetch);
  mount(<Editor />);
  expect(screen.getByRole("status").textContent).toContain("Loading editor");
  await screen.findByText("Next");
  fireEvent.click(screen.getByText("Next"));
  await screen.findByText(/Enter a title/);
  for (const [name, value] of [
    ["Hosting institution", id],
    ["Title", draft.title],
    ["Start time", draft.start_at],
    ["End time", draft.end_at],
  ]) {
    fireEvent.change(screen.getByLabelText(name), { target: { value } });
  }
  fireEvent.click(screen.getByLabelText("Debates"));
  fireEvent.click(screen.getByText("Next"));
  await screen.findByRole("button", { name: "Back" });
  fireEvent.change(screen.getByLabelText("Registration mode"), {
    target: { value: "team" },
  });
  expect(screen.getByLabelText("Minimum team size")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Registration mode"), {
    target: { value: "individual" },
  });
  fireEvent.change(screen.getByLabelText("Event format"), {
    target: { value: "online" },
  });
  expect(screen.queryByLabelText("Venue")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Save draft" }));
  await waitFor(() =>
    expect(push).toHaveBeenCalledWith("/organizer/events/" + id + "/preview"),
  );
  expect(calls).toHaveLength(1);
  expect(JSON.parse(String(calls[0].body))).toMatchObject({
    category_ids: [id],
    venue_id: null,
    minimum_team_size: null,
    title: draft.title,
  });
});
it("displays submitted content and keeps ungranted review actions unavailable", () => {
  mount(
    <>
      <Preview
        data={{
          event,
          institution: "College",
          categories: ["Debates"],
          venue: null,
          actions: [],
        }}
      />
      <Actions event={event} actions={[]} />
    </>,
  );
  expect(screen.getByText("Forum")).toBeTruthy();
  expect(screen.getByText(/Version 2/)).toBeTruthy();
  expect(screen.queryByText("Approve event")).toBeNull();
  expect(screen.queryByText("Edit draft")).toBeNull();
});
it("requires rejection reason, prevents duplicate review and surfaces a stale version", async () => {
  let finish!: (value: Response) => void;
  const fetch = vi.fn(
    () =>
      new Promise<Response>((resolve) => {
        finish = resolve;
      }),
  );
  vi.stubGlobal("fetch", fetch);
  mount(<Actions event={event} actions={["approve", "reject"]} />);
  const reject = screen.getByText("Reject event");
  fireEvent.click(reject);
  expect(screen.getByRole("alert").textContent).toContain("reason");
  expect(fetch).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText("Rejection reason"), {
    target: { value: "Needs dates" },
  });
  fireEvent.click(reject);
  await screen.findByText("Saving…");
  fireEvent.click(screen.getByText("Approve event"));
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/events/" + id + "/reject",
    expect.objectContaining({
      body: JSON.stringify({
        version: 2,
        rejection_reason: "Needs dates",
        remarks: "",
      }),
    }),
  );
  finish(
    Response.json({ error: { message: "Version conflict" } }, { status: 409 }),
  );
  await screen.findByText(/Reload the latest version/);
});
it("invalidates editor catalogs, approval queues and discovery together without clearing identity", async () => {
  const client = new QueryClient();
  for (const key of ["venues", "categories", "queue", "public"])
    client.setQueryData(["events", key], []);
  client.setQueryData(["me"], { id });
  await refreshEvents(client);
  expect(
    client
      .getQueryCache()
      .findAll({ queryKey: ["events"] })
      .every((q) => q.state.isInvalidated),
  ).toBe(true);
  expect(client.getQueryState(["me"])?.isInvalidated).toBe(false);
});
it("does not show foreign review rows when no host is authorized", async () => {
  const fetch = vi.fn(async () => Response.json([]));
  vi.stubGlobal("fetch", fetch);
  mount(<Queue />);
  expect((await screen.findByRole("alert")).textContent).toContain(
    "permission",
  );
  expect(fetch).toHaveBeenCalledTimes(1);
});
it("rejects a malformed public response without rendering private data", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => Response.json([{ title: "Private value" }])),
  );
  mount(<Discovery />);
  await screen.findByText(/Could not load events/);
  expect(screen.queryByText("Private value")).toBeNull();
});

it("keeps the original editor version on background refresh and reports a conflicting save", async () => {
  const writes: RequestInit[] = [];
  const fetch = vi.fn(async (path: string, opts: RequestInit) => {
    if (opts.method === "PUT") {
      writes.push(opts);
      return Response.json(
        { error: { message: "Version conflict" } },
        { status: 409 },
      );
    }
    return Response.json(
      path.includes("event-hosts") ? [{ name: "College", id }] : [],
    );
  });
  vi.stubGlobal("fetch", fetch);
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const view = (version: number) => (
    <QueryClientProvider client={client}>
      <Editor initial={{ ...event, version, status: "draft" }} />
    </QueryClientProvider>
  );
  const { rerender } = render(view(3));
  await screen.findByText("Next");
  fireEvent.change(screen.getByLabelText("Title"), {
    target: { value: "My changes" },
  });
  rerender(view(4));
  fireEvent.click(screen.getByText("Next"));
  fireEvent.click(await screen.findByRole("button", { name: "Save draft" }));
  await screen.findByText(/Version conflict/);
  expect(JSON.parse(String(writes[0].body))).toMatchObject({
    version: 3,
    title: "My changes",
  });
  expect(push).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Back"));
  expect((screen.getByLabelText("Title") as HTMLInputElement).value).toBe(
    "My changes",
  );
});
