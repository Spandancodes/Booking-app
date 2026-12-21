import "./diagnostics";
import { captureGallery } from "./phase3-gallery";
import { expect, test, type BrowserContext, type Page } from "@playwright/test";
import { randomUUID } from "node:crypto";
import { login, emailToken } from "./helpers";

// Retain sessions in memory only. Every scenario creates fresh contexts and
// event data, while a single login per role respects the real sign-in limit.
const roles = [
  "producer",
  "reviewer",
  "visitor",
  "partner",
  "curator",
] as const;
type Role = (typeof roles)[number];
const sessions = new Map<
  Role,
  Awaited<ReturnType<BrowserContext["storageState"]>>
>();
// A failed Playwright test starts a fresh worker. Only sign in roles that
// the remaining journeys actually need, keeping the real rate limit intact.
async function sessionFor(page: Page, role: Role) {
  const cached = sessions.get(role);
  if (cached) return cached;
  const context = await page.context().browser()!.newContext({
    baseURL: process.env.E2E_URL,
  });
  try {
    await login(
      await context.newPage(),
      role + "@example.org",
      "acceptance-" + role + "-123",
    );
    const state = await context.storageState();
    sessions.set(role, state);
    return state;
  } finally {
    await context.close();
  }
}

const contexts: BrowserContext[] = [];
test.afterEach(async () => {
  await Promise.all(contexts.splice(0).map((c) => c.close()));
});
async function actor(page: Page, role: Role) {
  const context = await page
    .context()
    .browser()!
    .newContext({
      baseURL: process.env.E2E_URL,
      storageState: await sessionFor(page, role),
    });
  contexts.push(context);
  return context.newPage();
}
function button(page: Page, name: string) {
  return page.getByRole("button", { name, exact: true });
}
async function state(page: Page, status: string) {
  await expect(page.locator(".event-state")).toContainText(
    status + " · Version",
  );
}
async function create(
  page: Page,
  visibility = "public",
  multi = false,
  category = "Debates",
) {
  await page.context().addCookies((await sessionFor(page, "producer")).cookies);
  const title = "Debate " + randomUUID().slice(0, 12);
  await page.goto("/organizer");
  await page.getByRole("link", { name: "Create event" }).click();
  await page
    .getByRole("combobox", { name: "Hosting institution" })
    .selectOption({ label: "Acceptance College" });
  await page.getByLabel("Title", { exact: true }).fill(title);
  await page.getByLabel("Short description").fill("Campus speakers");
  await page.getByLabel("Full description").fill("A day of debate.");
  await page.getByLabel(category, { exact: true }).check();
  const year = new Date().getFullYear() + 1;
  await page.getByLabel("Start time").fill(year + "-06-04T10:00");
  await page
    .getByLabel("End time")
    .fill(year + (multi ? "-06-06T11:00" : "-06-04T11:00"));
  await button(page, "Next").click();
  await page
    .getByRole("combobox", { name: "Venue", exact: true })
    .selectOption({ label: "Assembly Hall · 300 seats" });
  await page
    .getByRole("combobox", { name: "Visibility" })
    .selectOption(visibility);
  await button(page, "Save draft").click();
  await state(page, "draft");
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
  return title;
}
async function submit(page: Page) {
  await button(page, "Submit for approval").click();
  await state(page, "pending approval");
}
async function review(page: Page, title: string) {
  const admin = await actor(page, "reviewer");
  await admin.goto("/institution/events/approvals");
  await admin.getByRole("link", { name: title, exact: true }).click();
  await expect(admin.getByText("A day of debate.")).toBeVisible();
  return admin;
}
async function publish(page: Page) {
  const title = await create(page);
  await submit(page);
  const admin = await review(page, title);
  await admin.getByLabel("Review remarks").fill("Internal review record");
  await button(admin, "Approve event").click();
  await state(admin, "approved");
  await button(page, "Refresh status").click();
  await button(page, "Publish event").click();
  await state(page, "published");
  return title;
}
async function edit(page: Page, title: string) {
  await page.getByRole("link", { name: "Edit draft" }).click();
  await page.getByLabel("Title", { exact: true }).fill(title);
  await button(page, "Next").click();
  await button(page, "Save draft").click();
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
}
test("EVENT-01 organizer creates and edits a persisted draft", async ({
  page,
}) => {
  const title = await create(page);
  await edit(page, title + " revised");
  await page.reload();
  await expect(
    page.getByRole("heading", { name: title + " revised" }),
  ).toBeVisible();
  await expect(page.getByText("Debates", { exact: true })).toBeVisible();
  await expect(page.locator(".event-state")).toContainText("Version 2");
});
test("EVENT-02 independent review and organizer publication", async ({
  page,
}) => {
  const title = await publish(page);
  await page.goto("/organizer/events");
  await expect(
    page.getByRole("article").filter({ hasText: title }),
  ).toContainText("published");
});
test("EVENT-03 student browses by category and opens a public event", async ({
  page,
}) => {
  const title = await publish(page);
  const student = await actor(page, "visitor");
  await student.goto("/events");
  await student
    .getByRole("combobox", { name: "Browse by category" })
    .selectOption({ label: "Debates" });
  await student.getByRole("link", { name: title, exact: true }).click();
  await expect(student.getByText("A day of debate.")).toBeVisible();
  await expect(student.locator("main")).not.toContainText(
    "Internal review record",
  );
  await expect(student.locator("main")).toContainText("Acceptance College");
});
test("EVENT-04 rejection, correction and resubmission", async ({ page }) => {
  const title = await create(page);
  await submit(page);
  const admin = await review(page, title);
  await admin.getByLabel("Rejection reason").fill("Clarify the title");
  await button(admin, "Reject event").click();
  await state(admin, "rejected");
  await page.reload();
  await expect(page.getByText("Clarify the title")).toBeVisible();
  await button(page, "Return to draft").click();
  await edit(page, title + " finals");
  await submit(page);
  await expect(page.getByText("Version 6 · pending")).toBeVisible();
  await expect(page.getByText("Version 2 · rejected")).toBeVisible();
});
test("EVENT-05 foreign administrator cannot inspect, edit or approve a private event", async ({
  page,
}) => {
  const title = await create(page, "private");
  await submit(page);
  const id = page.url().split("/").at(-2);
  const other = await actor(page, "partner");
  await other.goto("/institution/events/approvals");
  await expect(other.getByText("No pending submissions.")).toBeVisible();
  for (const path of [
    "/institution/events/" + id + "/review",
    "/organizer/events/" + id + "/edit",
  ]) {
    await other.goto(path);
    await expect(other.locator("main").getByRole("alert")).toContainText(
      "unavailable",
    );
    await expect(other.locator("main")).not.toContainText(title);
  }
  const admin = await review(page, title);
  await button(admin, "Approve event").click();
  await state(admin, "approved");
  await page.reload();
  await button(page, "Publish event").click();
  await state(page, "published");
  await other.goto(
    "/events/" + title.toLowerCase().replace(" ", "-") + "-" + id,
  );
  await expect(other.locator("main").getByRole("alert")).toContainText(
    "unavailable",
  );
  await expect(other.locator("main")).not.toContainText(title);
});
test("EVENT-06 cancellation removes the public detail and listing", async ({
  page,
}) => {
  const title = await publish(page);
  const student = await actor(page, "visitor");
  await student.goto("/events");
  await student.getByRole("link", { name: title, exact: true }).click();
  await expect(student.getByText("A day of debate.")).toBeVisible();
  await page.getByLabel("Cancellation reason").fill("Campus closure");
  await button(page, "Cancel event").click();
  await state(page, "cancelled");
  await student.reload();
  await expect(student.locator("main").getByRole("alert")).toContainText(
    "unavailable",
  );
  // Assert absence only after the real listing response has rendered.
  const refreshed = student.waitForResponse(
    (r) =>
      new URL(r.url()).pathname === "/api/v1/public/events" &&
      r.status() === 200,
  );
  await student.goto("/events");
  await refreshed;
  await expect(
    student
      .locator("main article")
      .first()
      .or(student.getByText("No published events here yet.")),
  ).toBeVisible();
  await expect(
    student.getByRole("link", { name: title, exact: true }),
  ).toHaveCount(0);
});

async function configure(page: Page) {
  await page.getByRole("link", { name: "Event configuration" }).click();
  await expect(
    page.getByRole("heading", { name: /Configuration/ }),
  ).toBeVisible();
}
async function back(page: Page) {
  await page.getByRole("link", { name: "Back to preview" }).click();
  await page.waitForURL("**/preview");
}
async function release(page: Page, title: string) {
  await submit(page);
  const admin = await review(page, title);
  await button(admin, "Approve event").click();
  await state(admin, "approved");
  await button(page, "Refresh status").click();
  await button(page, "Publish event").click();
  await state(page, "published");
}
async function openPublic(page: Page, title: string) {
  const student = await actor(page, "visitor");
  await student.goto(
    "/events/" +
      title.toLowerCase().replace(" ", "-") +
      "-" +
      page.url().split("/").at(-2),
  );
  await expect(
    student.getByRole("heading", { name: title, exact: true }),
  ).toBeVisible();
  return student;
}

test("CONFIG-01 multiple festival children", async ({ page }) => {
  const title = await create(page);
  await configure(page);
  for (const suffix of [" morning", " evening"]) {
    await page.getByLabel("Sub-event title").fill(title + suffix);
    await button(page, "Create sub-event").click();
    await expect(
      page.getByRole("link", { name: title + suffix }),
    ).toBeVisible();
  }
  await page.reload();
  await expect(page.getByRole("link", { name: "Configure child" })).toHaveCount(
    2,
  );
});

test("CONFIG-02 multi-day venue conflict and adjacent sessions", async ({
  page,
}) => {
  await create(page, "public", true);
  await configure(page);
  const day = new Date().getFullYear() + 1 + "-06-05T10:00";
  async function session(name: string) {
    await page.getByLabel("Session title").last().fill(name);
    await page.getByLabel("Session format").last().selectOption("physical");
    await page
      .getByLabel("Session venue")
      .last()
      .selectOption({ label: "Assembly Hall" });
    await page.getByLabel("Reserve exclusively").last().check();
  }
  await session("Start");
  await page.getByLabel("Session end").last().fill(day);
  await button(page, "Add session").click();
  await expect(page.getByText("Start · active")).toBeVisible();
  await session("Final");
  await button(page, "Add session").click();
  await expect(page.locator("main").getByRole("alert")).toContainText(
    "Conflict",
  );
  await expect(page.getByLabel("Session title").last()).toHaveValue("Final");
  await page.getByLabel("Session start").last().fill(day);
  await button(page, "Add session").click();
  await expect(page.getByText("Final · active")).toBeVisible();
  // Release both draft holds for the repeat run.
  for (const name of ["Start", "Final"]) {
    const row = page
      .locator("article")
      .filter({ hasText: name + " · active" })
      .last();
    await row.locator("summary").click();
    await row.getByRole("button", { name: "Remove session" }).click();
    await expect(page.getByText(name + " · active")).toHaveCount(0);
  }
});
test("CONFIG-03 restricted schedule assignment", async ({ page }) => {
  await create(page);
  const unrelated = page.url().replace("/preview", "/configure");
  const title = await create(page);
  const admin = await actor(page, "reviewer");
  await admin.goto("/organizer/events");
  await admin.getByText("Other institution events you manage").click();
  await admin.getByRole("link", { name: title, exact: true }).click();
  await configure(admin);
  await admin.getByLabel("Search active members").fill("Visitor");
  await admin
    .getByRole("combobox", { name: "Member", exact: true })
    .selectOption({ label: "Fictional Visitor" });
  await admin
    .getByRole("combobox", { name: "Responsibility", exact: true })
    .selectOption("schedule");
  await button(admin, "Assign organizer").click();
  await expect(button(admin, "Revoke assignment")).toBeVisible();
  const student = await actor(page, "visitor");
  await student.goto("/organizer");
  await student.getByRole("link", { name: title + " · schedule" }).click();
  await expect(button(student, "Add session")).toBeVisible();
  await expect(button(student, "Upload file")).toHaveCount(0);
  await student.goto(unrelated);
  await expect(student.locator("main").getByRole("alert")).toContainText(
    "unavailable",
  );
});

test("CONFIG-04 student eligibility", async ({ page }) => {
  const title = await create(page);
  await configure(page);
  await page.getByLabel("Education levels").fill("school");
  await button(page, "Save eligibility").click();
  await expect(page.getByText("Saved", { exact: true })).toBeVisible();
  await back(page);
  await release(page, title);
  const student = await openPublic(page, title);
  await button(student, "Check my eligibility").click();
  await expect(student.getByText("ineligible · levels")).toBeVisible();
});

function brochure() {
  let doc = "%PDF-1.4\n";
  const offsets: number[] = [];
  for (const obj of [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 100 100] >>",
  ]) {
    offsets.push(doc.length);
    doc += offsets.length + " 0 obj\n" + obj + "\nendobj\n";
  }
  const start = doc.length;
  doc +=
    "xref\n0 4\n0000000000 65535 f \n" +
    offsets.map((o) => String(o).padStart(10, "0") + " 00000 n \n").join("");
  return Buffer.from(
    doc +
      "trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n" +
      start +
      "\n%%EOF\n",
  );
}
test("CONFIG-05 approved poster and brochure", async ({ page }) => {
  const title = await create(page);
  await configure(page);
  const image = await page.locator("h1").screenshot();
  await page.getByLabel("Choose file").setInputFiles({
    name: "poster.png",
    mimeType: "image/png",
    buffer: image,
  });
  await button(page, "Upload file").click();
  await expect(page.getByAltText("Event poster")).toBeVisible();
  await page.getByLabel("Media type").selectOption("brochure");
  await page.getByLabel("Choose file").setInputFiles({
    name: "program.pdf",
    mimeType: "application/pdf",
    buffer: brochure(),
  });
  await button(page, "Upload file").click();
  await expect(page.getByText("Download brochure")).toBeVisible();
  await back(page);
  await release(page, title);
  const student = await openPublic(page, title);
  await expect(student.getByAltText("Event poster")).toBeVisible();
  const file = await student
    .getByText("Download brochure")
    .getAttribute("href");
  const response = await student.request.get(file!);
  expect(response.status()).toBe(200);
  expect((await response.body()).equals(brochure())).toBe(true);
});

test("CONFIG-06 invitation acceptance requires the recipient", async ({
  page,
  request,
}) => {
  const title = await create(page, "invitation_only");
  await release(page, title);
  await configure(page);
  await page.getByLabel("Recipient email").fill("visitor@example.org");
  await button(page, "Send invitation").click();
  await expect(page.getByText(/ · pending · /)).toBeVisible();
  const token = await emailToken(request, "visitor@example.org", "invitation");
  for (const role of ["partner", "visitor"] as const) {
    const guest = await actor(page, role);
    try {
      await guest.goto("/invitation#token=" + token);
    } catch {
      throw new Error("Could not open invitation");
    }
    await expect.poll(() => new URL(guest.url()).hash.length).toBe(0);
    await button(guest, "Accept invitation").click();
    if (role === "partner")
      await expect(guest.locator("main").getByRole("alert")).toContainText(
        "unavailable",
      );
    else
      await expect(guest.getByRole("heading", { name: title })).toBeVisible();
  }
});
test("CONFIG-07 material change requires fresh review", async ({ page }) => {
  const title = await publish(page);
  const student = await openPublic(page, title);
  await button(page, "Return to draft").click();
  await state(page, "draft");
  await configure(page);
  await page.getByLabel("Session title").fill("New panel");
  await button(page, "Add session").click();
  await expect(page.getByText("New panel · active")).toBeVisible();
  await student.reload();
  await expect(student.locator("main").getByRole("alert")).toContainText(
    "unavailable",
  );
  await back(page);
  await expect(button(page, "Publish event")).toHaveCount(0);
  await release(page, title);
  await student.reload();
  await expect(student.getByText("New panel", { exact: true })).toBeVisible();
});

// Every run creates independent, fictional identities. No shared bookings across repeats.
async function performer(page: Page, image = false) {
  const name = "DJ " + randomUUID().slice(0, 8);
  const owner = await actor(page, "producer");
  await owner.goto("/organizer/artists");
  await owner.getByLabel("Stage name").first().fill(name);
  await owner.getByLabel("Techno", { exact: true }).first().check();
  await button(owner, "Create artist").click();
  const profile = owner.getByRole("article").filter({ hasText: name });
  await expect(profile).toContainText("pending");
  if (image) {
    await profile.getByLabel("Portrait").setInputFiles({
      name: "artist.png",
      mimeType: "image/png",
      buffer: await owner.locator("h1").screenshot(),
    });
    const uploaded = owner.waitForResponse(
      (r) =>
        r.url().includes("/image?version=") && r.request().method() === "POST",
    );
    await profile.getByRole("button", { name: "Upload portrait" }).click();
    expect((await uploaded).ok()).toBeTruthy();
  }
  const admin = await actor(page, "curator");
  await admin.goto("/admin/artists");
  const card = admin.getByRole("article").filter({ hasText: name });
  await card.getByRole("button", { name: "Mark verified" }).click();
  await expect(card.locator("strong")).toHaveText("verified");
  return name;
}
async function lineup(page: Page) {
  await page.getByRole("link", { name: "Lineup and program" }).click();
  await expect(
    page.getByRole("heading", { name: "Billing", exact: true }),
  ).toBeVisible();
}
async function addArtist(page: Page, name: string, role = "headliner") {
  await page.getByLabel("Search verified artists").fill(name);
  await page
    .getByRole("combobox", { name: "Performer", exact: true })
    .selectOption({ label: name });
  await page.getByLabel("Billing role").last().selectOption(role);
  await page.getByLabel("Announcement").last().selectOption("announced");
  await button(page, "Add artist").click();
  await expect(
    page.getByText(name + " · " + role + " · announced"),
  ).toBeVisible();
}
async function stage(page: Page, name: string) {
  await page.getByLabel("Stage name").last().fill(name);
  await button(page, "Add stage").click();
  await expect(page.locator("strong").filter({ hasText: name })).toBeVisible();
}
async function slot(
  page: Page,
  title: string,
  start = "04T10:00",
  end = "04T10:30",
) {
  const date = new Date().getFullYear() + 1 + "-06-";
  await page.getByLabel("Session title").last().fill(title);
  await page.getByLabel("Session format").last().selectOption("physical");
  await page
    .getByLabel("Session venue")
    .last()
    .selectOption({ label: "Assembly Hall" });
  await page
    .getByLabel("Session start")
    .last()
    .fill(date + start);
  await page
    .getByLabel("Session end")
    .last()
    .fill(date + end);
  await button(page, "Add session").click();
  await expect(page.getByText(title + " · active")).toBeVisible();
}
async function assign(
  page: Page,
  name: string,
  title: string,
  room: string,
  conflict = false,
) {
  await page
    .getByLabel("Performing artist")
    .last()
    .selectOption({ label: name });
  const s = page.getByLabel("Scheduled session").last();
  await s.selectOption(
    (await s
      .locator("option")
      .filter({ hasText: title })
      .getAttribute("value")) as string,
  );
  await page
    .getByLabel("Performance stage")
    .last()
    .selectOption({ label: room });
  await button(page, "Add performance").click();
  if (conflict)
    await expect(page.locator("main").getByRole("alert")).toContainText(
      "already scheduled",
    );
  else
    await expect(
      page.getByText(name + " · " + title + " · " + room),
    ).toBeVisible();
}
test("ENT-E2E-01 DJ night with approved portrait, billing and set times", async ({
  page,
}) => {
  const head = await performer(page, true),
    support = await performer(page);
  const title = await create(page, "public", false, "DJ nights");
  await configure(page);
  await slot(page, "Opening");
  await slot(page, "Finale", "04T10:30", "04T11:00");
  await back(page);
  await lineup(page);
  await addArtist(page, head);
  await addArtist(page, support, "support");
  await stage(page, "Main");
  await assign(page, support, "Opening", "Main");
  await assign(page, head, "Finale", "Main");
  await back(page);
  await release(page, title);
  const student = await openPublic(page, title);
  await expect(student.getByText("Main · " + head)).toBeVisible();
  await student.getByRole("link", { name: head }).click();
  await expect(student.getByAltText(head)).toBeVisible();
  await expect(student.getByRole("link", { name: title })).toBeVisible();
});
test("ENT-E2E-02 festival stages, multiple days and conflict recovery", async ({
  page,
}) => {
  const head = await performer(page),
    support = await performer(page);
  const title = await create(page, "public", true, "Cultural festivals");
  await configure(page);
  for (const t of [title + " Dance tent", title + " Choir"]) {
    await page.getByLabel("Sub-event title").fill(t);
    await button(page, "Create sub-event").click();
    await expect(
      page.getByRole("link", { name: t, exact: true }),
    ).toBeVisible();
  }
  await slot(page, "Launch");
  await slot(page, "Parallel");
  await slot(page, "Encore", "05T10:00", "05T11:00");
  await back(page);
  await lineup(page);
  await addArtist(page, head);
  await addArtist(page, support);
  await stage(page, "North");
  await stage(page, "South");
  await assign(page, head, "Launch", "North");
  await assign(page, support, "Parallel", "North", true);
  await assign(page, support, "Parallel", "South");
  await assign(page, head, "Encore", "South");
  await back(page);
  await release(page, title);
  const student = await openPublic(page, title);
  await student.getByLabel("Filter stage").selectOption("South");
  await expect(student.getByText("South · " + head)).toBeVisible();
  await expect(student.getByText("South · " + support)).toBeVisible();
});
test("ENT-E2E-03 shared artist cannot be booked twice", async ({ page }) => {
  const name = await performer(page);
  await create(page);
  await configure(page);
  await slot(page, "First");
  await back(page);
  await lineup(page);
  await addArtist(page, name);
  await stage(page, "Hall");
  await assign(page, name, "First", "Hall");
  await create(page);
  await configure(page);
  await slot(page, "Clash");
  await slot(page, "Later", "04T10:30", "04T11:00");
  await back(page);
  const admin = await actor(page, "reviewer");
  await admin.goto(page.url());
  await lineup(admin);
  await addArtist(admin, name);
  await stage(admin, "Second");
  await assign(admin, name, "Clash", "Second", true);
  await assign(admin, name, "Later", "Second");
});
test("ENT-E2E-04 advertised headliner replacement needs another review", async ({
  page,
}) => {
  const first = await performer(page),
    second = await performer(page);
  const title = await create(page);
  await lineup(page);
  await addArtist(page, first);
  await back(page);
  await release(page, title);
  await button(page, "Return to draft").click();
  await state(page, "draft");
  await lineup(page);
  await page.getByText("Edit billing").click();
  await button(page, "Remove artist").click();
  await expect(page.getByText("No artists booked.")).toBeVisible();
  await addArtist(page, second);
  await back(page);
  await state(page, "draft");
  await expect(button(page, "Publish event")).toHaveCount(0);
  await release(page, title);
  const student = await openPublic(page, title);
  await expect(student.getByRole("link", { name: second })).toBeVisible();
  await expect(student.locator("main")).not.toContainText(first);
});
test("ENT-E2E-05 foreign administrator cannot manage billing or artist", async ({
  page,
}) => {
  const name = await performer(page);
  await create(page);
  await lineup(page);
  await addArtist(page, name);
  const other = await actor(page, "partner");
  await other.goto(page.url());
  await expect(other.locator("main").getByRole("alert")).toContainText(
    "unavailable",
  );
  await expect(other.locator("main")).not.toContainText(name);
  await other.goto("/organizer/artists");
  await expect(other.getByText("No profiles yet.")).toBeVisible();
  await other.goto("/admin/artists");
  await expect(other.getByText("Artist management unavailable.")).toBeVisible();
});
test("ENT-E2E-06 adult-only content stays hidden, all ages festival remains visible", async ({
  page,
}) => {
  for (const policy of ["adult_only", "all_ages"]) {
    const title = await create(page, "public", false, "DJ nights");
    await lineup(page);
    await page.getByLabel("Audience policy").selectOption(policy);
    await button(page, "Save program").click();
    await expect(page.getByText("Saved", { exact: true })).toBeVisible();
    await back(page);
    await release(page, title);
    if (policy === "adult_only") {
      const visitor = await actor(page, "visitor");
      await visitor.goto(
        "/events/" +
          title.toLowerCase().replace(" ", "-") +
          "-" +
          page.url().split("/").at(-2),
      );
      await expect(visitor.locator("main").getByRole("alert")).toContainText(
        "unavailable",
      );
      await expect(visitor.locator("main")).not.toContainText(title);
    } else await openPublic(page, title);
  }
});

// Share the existing in-memory role sessions. Nothing is exported to storage.
const pulse = "Pulse · College DJ night";
async function discover(page: Page, q = "", city = "") {
  const student = await actor(page, "visitor");
  await student.goto("/");
  await expect(student.locator(".market-card").first()).toBeVisible();
  if (q || city) {
    await student.getByLabel("Search events").fill(q);
    await student.getByLabel("Host city").fill(city);
    await button(student, "Search").click();
    await expect(student).toHaveURL(/\?/);
  }
  return student;
}
function findEvent(page: Page, title: string) {
  return page
    .locator(".market-card")
    .filter({ has: page.getByRole("heading", { name: title, exact: true }) })
    .first();
}
async function preview(page: Page, name: string) {
  if (process.env.PHASE3_GALLERY !== "1") return;
  if (
    !/^\/(\?|$|artists\/|saved|institutions\/)/.test(
      new URL(page.url()).pathname,
    )
  )
    throw Error("Not a preview route");
  await page.screenshot({ path: "/gallery/" + name + ".png", fullPage: true });
}
test("DISCOVERY-E2E-01 city and approved DJ detail", async ({ page }) => {
  const student = await discover(page, "DJ night", "Pune");
  const card = findEvent(student, pulse);
  await expect(card).toContainText("Nova Tide");
  await preview(student, "city-search");
  await card.getByRole("link", { name: pulse }).click();
  await expect(student.getByRole("heading", { name: pulse })).toBeVisible();
});
test("DISCOVERY-E2E-02 committee", async ({ page }) => {
  const student = await discover(page, "United Nations Security Council");
  await expect(findEvent(student, "Meridian MUN")).toBeVisible();
  await preview(student, "mun");
});
test("DISCOVERY-E2E-03 competition tracks", async ({ page }) => {
  const student = await discover(page, "Robotics");
  await expect(findEvent(student, "Circuit Sprint")).toBeVisible();
  await preview(student, "tracks");
});
test("DISCOVERY-E2E-04 sport, date and location", async ({ page }) => {
  const student = await discover(page);
  await preview(student, "home");
  await button(student, "Filters").click();
  await student.getByLabel("Host city").fill("Pune");
  await student
    .getByLabel("From", { exact: true })
    .fill(new Date().toISOString().slice(0, 10));
  await student
    .getByRole("combobox", { name: "Category", exact: true })
    .selectOption({ label: "Sports tournaments" });
  await button(student, "Apply filters").click();
  await expect(
    student.getByRole("heading", { level: 1, name: "Sports tournaments", exact: true }),
  ).toBeVisible();
  await expect(findEvent(student, "Varsity Cup")).toBeVisible();
  await preview(student, "sports");
  await student
    .locator(".domain-list")
    .getByRole("link", { name: "Marathons", exact: true })
    .click();
  await expect(
    student.getByRole("heading", { level: 1, name: "Marathons", exact: true }),
  ).toBeVisible();
  await expect(findEvent(student, "City Run")).toBeVisible();
  await preview(student, "category");
});
test("DISCOVERY-E2E-05 misspelling", async ({ page }) => {
  await expect(
    findEvent(await discover(page, "hackthon"), "Circuit Sprint"),
  ).toBeVisible();
});
async function savePulse(page: Page) {
  const student = await discover(page, "College DJ night", "Pune");
  const card = findEvent(student, pulse);
  await expect(card).toBeVisible();
  if (await card.getByText("Save event", { exact: true }).count())
    await card.getByText("Save event", { exact: true }).click();
  await expect(card.getByText("Remove from saved")).toBeVisible();
  await student.goto("/saved");
  await expect(findEvent(student, pulse)).toBeVisible();
  return student;
}
test("DISCOVERY-E2E-06 save and retrieve", async ({ page }) => {
  const student = await savePulse(page);
  await preview(student, "saved");
  await findEvent(student, pulse).getByText("Remove from saved").click();
  await expect(findEvent(student, pulse)).toHaveCount(0);
});
test("DISCOVERY-E2E-07 interest explanations", async ({ page }) => {
  const student = await actor(page, "visitor");
  await student.goto("/preferences");
  await student.getByLabel("Hackathons", { exact: true }).check();
  await button(student, "Save interests").click();
  await student.getByText("See recommendations").click();
  await expect(findEvent(student, "Circuit Sprint")).toContainText(
    "Matches your interest in Hackathons",
  );
  await preview(student, "picks");
});
test("DISCOVERY-E2E-08 artist follow and upcoming appearance", async ({
  page,
}) => {
  const student = await actor(page, "visitor");
  await student.goto("/artists/nova-tide");
  const control = student.getByRole("button", { name: /follow artist/i });
  await expect(control).toBeEnabled();
  if ((await control.textContent()) === "Follow artist") await control.click();
  await expect(button(student, "Unfollow artist")).toBeVisible();
  await expect(
    student.getByRole("link", { name: pulse, exact: true }),
  ).toBeVisible();
  await preview(student, "artist");
});
test("DISCOVERY-E2E-09 followed host", async ({ page }) => {
  const student = await discover(page, "Data Lab");
  await findEvent(student, "Data Lab").getByText("River College").click();
  const control = student.getByRole("button", { name: /follow institution/i });
  await expect(control).toBeEnabled();
  if ((await control.textContent()) === "Follow institution")
    await control.click();
  await expect(button(student, "Unfollow institution")).toBeVisible();
  await expect(findEvent(student, "Varsity Cup")).toBeVisible();
  await preview(student, "institution");
});
test("DISCOVERY-E2E-10 publication and removal", async ({ page }) => {
  const title = await publish(page);
  const student = await discover(page, title);
  await expect(findEvent(student, title)).toBeVisible();
  await page.getByLabel("Cancellation reason").fill("Venue closure");
  await button(page, "Cancel event").click();
  await state(page, "cancelled");
  await student.reload();
  await expect(
    student
      .locator(".market-card")
      .first()
      .or(student.getByText(/No events found/))
      .first(),
  ).toBeVisible();
  await expect(findEvent(student, title)).toHaveCount(0);
});
test("DISCOVERY-E2E-11 restricted event is excluded", async ({ page }) => {
  const student = await discover(page);
  for (const path of ["search", "suggestions", "me/search"]) {
    const response = await student.request.get(
      "/api/v1/discovery/" + path + "?q=Secret%20rehearsal&sort=recommended",
    );
    expect(response.ok()).toBeTruthy();
    expect(await response.text()).not.toContain("Secret rehearsal");
  }
});
test("DISCOVERY-E2E-12 saved results isolated on account switch", async ({
  page,
}) => {
  const student = await savePulse(page);
  await student.context().clearCookies();
  await student.context().addCookies((await sessionFor(page, "partner")).cookies);
  await student.reload();
  await expect(student.getByText(/No events found/)).toBeVisible();
  await expect(findEvent(student, pulse)).toHaveCount(0);
  await preview(student, "switched");
});
test("DISCOVERY-E2E-13 mobile filters", async ({ page }) => {
  const student = await actor(page, "visitor");
  await student.setViewportSize({ width: 390, height: 844 });
  await student.goto("/");
  await student.getByLabel("Search events").fill("Python");
  await button(student, "Filters").click();
  await student
    .getByRole("combobox", { name: "Category", exact: true })
    .selectOption({ label: "Workshops" });
  await button(student, "Apply filters").click();
  await expect(findEvent(student, "Data Lab")).toBeVisible();
  expect(
    await student.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await preview(student, "mobile");
  if (process.env.PHASE3_GALLERY === "1") {
    test.setTimeout(300000);
    await captureGallery(page, student, await actor(page, "producer"));
  }
});
