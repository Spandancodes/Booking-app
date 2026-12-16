import "@testing-library/jest-dom/vitest";
import React from "react";
import { it, expect, afterEach, vi } from "vitest";
import {
  render,
  screen,
  cleanup,
  fireEvent,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Lineup, Timetable } from "./lineup";
import { Directory, ArtistDesk } from "./artists";
import { localTime } from "./data";
const id = "7d446789-2092-4386-9df4-36bd0e7f6fa2";
const dj = {
  id,
  name: "DJ Echo",
  slug: "echo",
  genres: [],
  biography: "Test",
  artist_type: "dj",
  image: false,
};
const client = () =>
  new QueryClient({ defaultOptions: { queries: { retry: false } } });
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
it("filters by stage while retaining local times and billing", () => {
  const start_at = "2031-04-01T22:00:00Z";
  render(
    <Timetable
      data={{
        config: {},
        lineup: [
          { name: "Echo", role: "headliner", genres: ["House"], slug: "echo" },
        ],
        sets: ["A", "B"].map((stage) => ({
          stage,
          artist: "Echo",
          kind: "live",
          start_at,
          end_at: "2031-04-01T23:00:00Z",
        })),
      }}
    />,
  );
  fireEvent.change(screen.getByLabelText("Filter stage"), {
    target: { value: "B" },
  });
  expect(screen.queryByText("A · Echo")).toBeNull();
  expect(screen.getByText("B · Echo").parentNode).toHaveTextContent(
    localTime(start_at),
  );
  expect(screen.getByText("headliner")).toBeVisible();
});
it("filters the verified directory using encoded search and genre", async () => {
  const fetch = vi.fn(async (path: string) =>
    Response.json(path.endsWith("genres") ? [{ id, name: "House" }] : [dj]),
  );
  vi.stubGlobal("fetch", fetch);
  render(
    <QueryClientProvider client={client()}>
      <Directory />
    </QueryClientProvider>,
  );
  await screen.findByText("House");
  fireEvent.change(screen.getByLabelText("Genre"), { target: { value: id } });
  fireEvent.change(screen.getByLabelText("Search artists"), {
    target: { value: "A&B" },
  });
  await waitFor(() =>
    expect(fetch.mock.calls.at(-1)?.[0]).toContain(
      "q=A%26B&limit=20&offset=0&genre_id=" + id,
    ),
  );
  await screen.findByText(dj.name);
});
it("validates artist identity and submits selected genres for review", async () => {
  const fetch = vi.fn(async (path: string, init: RequestInit) =>
    Response.json(
      init.method === "POST"
        ? {}
        : path.includes("users/me/artists")
          ? []
          : [{ id, name: "House", version: 1 }],
    ),
  );
  vi.stubGlobal("fetch", fetch);
  render(
    <QueryClientProvider client={client()}>
      <ArtistDesk />
    </QueryClientProvider>,
  );
  const name = await screen.findByLabelText("Stage name");
  expect(name).toBeInvalid();
  fireEvent.change(name, { target: { value: "DJ Echo" } });
  fireEvent.click(screen.getByLabelText("House"));
  fireEvent.click(screen.getByText("Create artist"));
  await screen.findByText("Saved");
  expect(
    JSON.parse(
      String(fetch.mock.calls.find((c) => c[1].method === "POST")?.[1].body),
    ),
  ).toMatchObject({ name: "DJ Echo", genre_ids: [id], institution_id: id });
});
it("retains the proposed stage on stale versions and refetches only on success", async () => {
  const cache = client();
  const invalidate = vi.spyOn(cache, "invalidateQueries");
  let fail = true;
  vi.stubGlobal("fetch", async (path: string, init: RequestInit) => {
    if (init.method === "POST")
      return fail
        ? Response.json({ error: { message: "Conflict" } }, { status: 409 })
        : Response.json({});
    return Response.json(
      path.endsWith("/program")
        ? { version: 2, status: "draft", fields: { general: [] } }
        : path.endsWith("configuration")
          ? { venues: [{ id, name: "Hall" }] }
          : [],
    );
  });
  render(
    <QueryClientProvider client={cache}>
      <Lineup id={id} />
    </QueryClientProvider>,
  );
  expect(screen.getByRole("status")).toBeVisible();
  const name = await screen.findByLabelText("Stage name");
  expect(screen.getByText(/renewed approval/)).toBeVisible();
  fireEvent.change(name, { target: { value: "Main" } });
  fireEvent.click(screen.getByText("Add stage"));
  expect(await screen.findByRole("alert")).toHaveTextContent("Reload");
  expect(name).toHaveValue("Main");
  expect(invalidate).not.toHaveBeenCalled();
  fail = false;
  fireEvent.click(screen.getByText("Add stage"));
  await screen.findByText("Saved");
  expect(invalidate).toHaveBeenCalledWith({ queryKey: ["events"] });
});
