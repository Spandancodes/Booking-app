import "@testing-library/jest-dom/vitest";
import React from "react";
import { afterEach, beforeEach, it, expect, vi } from "vitest";
import {
  cleanup,
  render,
  screen,
  fireEvent,
  waitFor,
  within,
} from "@testing-library/react";
import { QueryClientProvider, QueryClient } from "@tanstack/react-query";
import { api } from "@/services/api";
import { Market } from "./market";
import { PreferencesPage, Follow } from "./account";
import { Navigation } from "@/components/navigation";

const push = vi.fn();
let params: URLSearchParams;
vi.mock("next/navigation", () => ({
  useSearchParams: () => params,
  useRouter: () => ({ push }),
  usePathname: () => "/",
}));
vi.mock("@/services/api", () => ({ api: vi.fn() }));
const request = vi.mocked(api);
const event = {
  id: "id",
  title: "Circuit Sprint",
  categories: ["Hackathons"],
  key: "sprint-id",
  institution: "College",
  institution_id: "host",
  city: "Pune",
  start_at: "2032-03-04T10:00:00Z",
  registration_mode: "team",
  event_format: "physical",
  reasons: ["Matches your interest in Hackathons"],
};
let viewer: string,
  saved: boolean,
  following: boolean,
  fail: boolean,
  empty: boolean;
let roles: string[];
beforeEach(() => {
  params = new URLSearchParams("sort=recommended");
  viewer = "student";
  saved = false;
  following = false;
  fail = false;
  empty = false;
  roles = ["student"];
  request.mockImplementation(async (path, method) => {
    if (path === "/users/me")
      return { id: viewer, email_verified_at: "yes" } as never;
    if (path === "/users/me/memberships")
      return [{ status: "active", roles }] as never;
    if (path.startsWith("/categories"))
      return [{ id: "tech", name: "Hackathons" }] as never;
    if (path.startsWith("/discovery/suggestions")) return [event] as never;
    if (path === "/discovery/me")
      return {
        artists: following ? [{ id: "dj", name: "DJ" }] : [],
        institutions: [],
        interests: [],
      } as never;
    if (path === "/discovery/me/saved/id") saved = method === "PUT";
    if (path === "/discovery/me/artists/dj") following = method === "PUT";
    if (path.includes("/search?")) {
      if (fail) throw Error("offline");
      return {
        items: empty
          ? []
          : [{ ...event, saved: saved && viewer === "student" }],
        more: true,
      } as never;
    }
    return [] as never;
  });
});
afterEach(() => {
  cleanup();
  request.mockReset();
  push.mockClear();
});
function mount(ui = <Market />) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
  return client;
}
it("renders event metadata and a reason", async () => {
  mount();
  const card = within(await screen.findByRole("article"));
  expect(card.getByRole("link", { name: "Circuit Sprint" })).toHaveAttribute(
    "href",
    "/events/sprint-id",
  );
  expect(card.getByText("Pune")).toBeVisible();
  expect(card.getByText(/Matches your interest/)).toBeVisible();
});
it("only requests the last debounced input", async () => {
  mount();
  await screen.findByRole("article");
  const input = screen.getByLabelText("Search events");
  fireEvent.change(input, { target: { value: "rob" } });
  fireEvent.change(input, { target: { value: "robotics" } });
  expect(screen.queryByRole("list")).toBeNull();
  await screen.findByRole("list");
  const calls = request.mock.calls.filter(([p]) => p.includes("suggestions"));
  expect(calls).toHaveLength(1);
  expect(calls[0][0]).toContain("q=robotics");
  expect(fireEvent.keyDown(input, { key: "Escape" })).toBe(false);
  expect(screen.queryByRole("list")).toBeNull();
  expect(input).toHaveValue("robotics");
  expect(fireEvent.keyDown(input, { key: "Escape" })).toBe(true);
});
it("opens filters, submits URL values and resets pagination", async () => {
  params.set("offset", "12");
  mount();
  await screen.findByRole("article");
  const toggle = screen.getByRole("button", { name: "Filters" });
  expect(toggle).toHaveAttribute("aria-expanded", "false");
  fireEvent.click(toggle);
  const category = screen.getByRole("combobox", { name: "Category" });
  expect(category).toBe(screen.getByLabelText("Category"));
  fireEvent.change(category, {
    target: { value: "tech" },
  });
  fireEvent.change(screen.getByLabelText("Host city"), {
    target: { value: "Pune" },
  });
  fireEvent.click(screen.getByText("Apply filters"));
  const url = push.mock.calls[0][0];
  expect(url).toContain("city=Pune");
  expect(url).toContain("category_id=tech");
  expect(url).not.toContain("offset");
});
it("carries query into next page", async () => {
  params.set("q", "robotics");
  mount();
  fireEvent.click(await screen.findByText("Next page"));
  expect(push.mock.calls[0][0]).toContain("q=robotics");
  expect(push.mock.calls[0][0]).toContain("offset=12");
});
it("shows empty results", async () => {
  empty = true;
  mount();
  await screen.findByText(/No events found/);
});
it("shows network errors", async () => {
  fail = true;
  mount();
  await screen.findByRole("alert");
});
it("shows a loading state", async () => {
  request.mockImplementation(() => new Promise(() => {}));
  mount();
  expect(screen.getByRole("status")).toBeVisible();
});
it("persists and removes a save", async () => {
  mount();
  fireEvent.click(await screen.findByText("Save event"));
  fireEvent.click(await screen.findByText("Remove from saved"));
  await screen.findByText("Save event");
  expect(saved).toBe(false);
});
it("switches private query keys by identity", async () => {
  saved = true;
  const client = mount();
  await screen.findByText("Remove from saved");
  viewer = "second";
  await client.invalidateQueries({ queryKey: ["me"] });
  await screen.findByText("Save event");
  expect(screen.queryByText("Remove from saved")).toBeNull();
  expect(
    client.getQueryCache().findAll({ queryKey: ["discovery", "second"] }),
  ).toHaveLength(1);
});
it("replaces explicit interests", async () => {
  mount(<PreferencesPage />);
  fireEvent.click(await screen.findByLabelText("Hackathons"));
  fireEvent.click(screen.getByLabelText("Robotics"));
  fireEvent.click(screen.getByText("Save interests"));
  await waitFor(() =>
    expect(request).toHaveBeenCalledWith("/discovery/me/interests", "PUT", {
      categories: ["tech"],
      topics: ["Robotics"],
    }),
  );
});
it("follows and unfollows", async () => {
  mount(<Follow kind="artists" id="dj" />);
  await waitFor(() => expect(screen.getByText("Follow artist")).toBeEnabled());
  fireEvent.click(screen.getByText("Follow artist"));
  fireEvent.click(await screen.findByText("Unfollow artist"));
  await screen.findByText("Follow artist");
});
it("shows administration only for active roles", async () => {
  const client = mount(<Navigation />);
  await screen.findByText("Account");
  expect(screen.queryByText("Manage members")).toBeNull();
  roles = ["institution_admin"];
  await client.invalidateQueries({ queryKey: ["nav"] });
  await screen.findByText("Manage members");
});
