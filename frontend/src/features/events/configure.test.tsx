import "@testing-library/jest-dom/vitest";
import React from "react";
import { it, expect, vi, afterEach } from "vitest";
import {
  render,
  fireEvent,
  screen,
  cleanup,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { TimeForm, Configure, interval } from "./configure";
import { localInput } from "./form-schema";
vi.mock("next/navigation", () => ({ useRouter: () => ({}) }));
const id = "7d446789-2092-4386-9df4-36bd0e7f6fa2";
const e = {
  id,
  title: "Festival",
  start_at: "2030-05-12T10:00:00Z",
  end_at: "2030-05-13T10:00:00Z",
  rights: ["schedules"],
  venues: [{ id, name: "Hall" }],
  visibility: "public",
  version: 2,
  parent: null,
  status: "draft",
};
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
function mount(
  rights: string[],
  response: () => Promise<Response>,
  items: unknown[] = [],
  status = "draft",
) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const fetch = vi.fn(async (path: string, options: RequestInit) => {
    if (options.method !== "GET") return response();
    if (path.endsWith("configuration"))
      return Response.json({
        ...e,
        rights,
        status,
        visibility: "invitation_only",
      });
    if (path.endsWith("eligibility"))
      return Response.json({
        minimum_age: null,
        maximum_age: null,
        guardian: false,
      });
    return Response.json(items);
  });
  vi.stubGlobal("fetch", fetch);
  render(
    <QueryClientProvider client={client}>
      <Configure id={id} />
    </QueryClientProvider>,
  );
  return { fetch, client };
}
it("keeps local instants across days and rejects reversed intervals", () => {
  const a = localInput(e.start_at),
    b = localInput(e.end_at);
  expect(interval(a, b, e).end_at).toBe(new Date(e.end_at).toISOString());
  expect(() => interval(b, a, e)).toThrow();
});
it("limits the child payload to draft fields", async () => {
  const save = vi.fn();
  render(<TimeForm child e={e} save={save} />);
  fireEvent.change(screen.getByLabelText("Sub-event title"), {
    target: { value: "Debate" },
  });
  fireEvent.click(screen.getByText("Create sub-event"));
  await waitFor(() => expect(save).toHaveBeenCalledOnce());
  expect(save.mock.calls[0][0].path).toBe("/sub-events");
  expect(save.mock.calls[0][0].body).not.toHaveProperty("status");
});
it("retains a conflicting booking and hides other managers' controls", async () => {
  mount(["schedules"], async () => Response.json({}, { status: 409 }));
  expect(screen.getByRole("status")).toHaveTextContent("Loading");
  const title = await screen.findByLabelText("Session title");
  expect(screen.getByText(/renewed approval/)).toBeVisible();
  expect(screen.queryByText("Assign organizer")).toBeNull();
  fireEvent.change(title, { target: { value: "Final" } });
  fireEvent.change(screen.getByLabelText("Session format"), {
    target: { value: "physical" },
  });
  fireEvent.change(screen.getByLabelText("Session venue"), {
    target: { value: id },
  });
  fireEvent.click(screen.getByText("Add session"));
  expect(await screen.findByRole("alert")).toHaveTextContent("Conflict");
  expect(title).toHaveValue("Final");
});
it("makes a restricted empty institution list explicit", async () => {
  mount(["eligibility"], async () => Response.json({}));
  fireEvent.click(await screen.findByLabelText("Restrict institutions"));
  expect(screen.getByText("Empty selection admits nobody.")).toBeVisible();
});
it("rejects a mismatched file before upload", async () => {
  const send = vi.fn();
  mount(["media"], send);
  const input = await screen.findByLabelText("Choose file");
  fireEvent.submit(input.closest("form")!);
  expect(await screen.findByRole("alert")).toHaveTextContent("5 MiB");
  expect(send).not.toHaveBeenCalled();
});
it("disables duplicate writes and invalidates the event cache", async () => {
  let finish!: (r: Response) => void;
  const send = vi.fn(
    () =>
      new Promise<Response>((resolve) => {
        finish = resolve;
      }),
  );
  const { client } = mount(["eligibility"], send);
  const invalidate = vi.spyOn(client, "invalidateQueries");
  const button = await screen.findByText("Save eligibility");
  fireEvent.click(button);
  await waitFor(() => expect(button).toBeDisabled());
  fireEvent.click(button);
  expect(send).toHaveBeenCalledOnce();
  finish(Response.json({}));
  await waitFor(() =>
    expect(invalidate).toHaveBeenCalledWith({ queryKey: ["events"] }),
  );
});
it("does not expose assignment controls until the administrator grant is present", async () => {
  mount(["assign"], async () => Response.json({}));
  const search = await screen.findByLabelText("Search active members");
  fireEvent.change(search, { target: { value: "Sam" } });
  expect(screen.getByRole("combobox", { name: "Member" })).toBeRequired();
  expect(screen.getByRole("combobox", { name: "Responsibility" })).toHaveValue(
    "lead",
  );
  expect(screen.queryByText("Add session")).toBeNull();
});
it("sends replacements with the original media identity and frozen version", async () => {
  const send = vi.fn(async () => Response.json({}));
  const { fetch } = mount(["media"], send, [
    { id, media_type: "poster", display_order: 0 },
  ]);
  await screen.findByText("Delete poster");
  fireEvent.change(screen.getByLabelText("Replace"), { target: { value: id } });
  const input = screen.getByLabelText("Choose file");
  const original = FormData.prototype.get;
  const get = vi.spyOn(FormData.prototype, "get").mockImplementation(function (
    this: FormData,
    k,
  ) {
    return k === "file"
      ? new File(["sample"], "a.png", { type: "image/png" })
      : original.call(this, k);
  });
  try {
    fireEvent.submit(input.closest("form")!);
    await waitFor(() => expect(send).toHaveBeenCalledOnce());
    expect(
      fetch.mock.calls.find(([, opts]) => opts.method === "POST")?.[0],
    ).toContain("version=2&kind=poster&replace=" + id);
  } finally {
    get.mockRestore();
  }
});
it("requires a recipient email for a published invitation", async () => {
  const send = vi.fn();
  mount(["invitations"], send, [], "published");
  const email = await screen.findByLabelText("Recipient email");
  fireEvent.change(email, { target: { value: "bad-address" } });
  expect(email).toBeInvalid();
  fireEvent.click(screen.getByText("Send invitation"));
  expect(send).not.toHaveBeenCalled();
});

it("keeps the draft agenda editable after a network interruption", async () => {
  mount(["schedules"], async () => { throw new TypeError("offline"); });
  const title=await screen.findByLabelText("Session title");
  fireEvent.change(title,{target:{value:"Rescheduled"}});
  fireEvent.click(screen.getByText("Add session"));
  expect(await screen.findByRole("alert")).toHaveTextContent("Could not reach");
  expect(title).toHaveValue("Rescheduled");
  expect(title).toBeEnabled();
});
