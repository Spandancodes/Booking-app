import { writeFileSync } from "node:fs";
import { expect, type Page } from "@playwright/test";

// Preview only. No account-action URLs, cookies or auth storage are serialized.
export async function captureGallery(
  guest: Page,
  student: Page,
  organizer: Page,
) {
  if (
    process.env.PHASE3_GALLERY !== "1" ||
    process.env.E2E_ISOLATED !== "1" ||
    process.env.E2E_URL !== "http://frontend:3000"
  )
    throw Error("Isolated preview required");
  const cards = (p: Page) => p.locator(".market-card").first();
  const entries: {
    name: string;
    route: string;
    description: string;
    file: string;
    viewport: string;
  }[] = [];
  for (const [width, height] of [
    [1440, 900],
    [768, 1024],
    [390, 844],
  ]) {
    const viewport = width + "×" + height;
    for (const p of [guest, student, organizer])
      await p.setViewportSize({ width, height });
    async function shot(page: Page, name: string, description: string) {
      const url = new URL(page.url());
      if (
        url.origin !== process.env.E2E_URL ||
        url.hash ||
        !/^\/(?:$|events\/|artists\/|institutions\/|preferences$|saved$|dashboard\/security$|organizer$)/.test(
          url.pathname,
        )
      )
        throw Error("Unexpected preview route");
      const file = width + "-" + entries.length + ".png";
      await page.evaluate(() => document.fonts.ready.then(() => undefined));
      await page.screenshot({
        path: "/gallery/" + file,
        fullPage: true,
        animations: "disabled",
        mask: [page.locator("input[type=password],input[type=email]")],
      });
      entries.push({ name, route: url.pathname, description, file, viewport });
    }
    await guest.goto("/");
    await expect(cards(guest)).toBeVisible();
    await expect(guest.getByLabel("Account sign in")).toBeVisible();
    await shot(
      guest,
      "Anonymous homepage",
      "Discovery without an account or location sharing.",
    );
    await student.goto("/");
    await expect(student.getByText("Picked for you")).toBeVisible();
    await expect(cards(student)).toBeVisible();
    await shot(
      student,
      "Student homepage",
      "Personalized suggestions and cross-domain navigation.",
    );
    await student.locator(".site-nav summary").click();
    await expect(
      student.locator(".site-nav").getByText("Interests"),
    ).toBeVisible();
    await shot(
      student,
      "Student navigation",
      "Account actions available to the visitor role.",
    );
    await student.locator(".site-nav summary").click();
    for (const name of [
      "College cultural festivals",
      "DJ nights",
      "Live concerts",
      "Model United Nations",
      "Hackathons",
      "Sports tournaments",
      "Field trips and excursions",
    ]) {
      await student.goto("/");
      const category = student
        .locator(".domain-list")
        .getByRole("link", { name, exact: true });
      await category.scrollIntoViewIfNeeded();
      await category.click();
      await expect(
        student.getByRole("heading", { name, exact: true, level: 1 }),
      ).toBeVisible();
      await expect(cards(student)).toBeVisible();
      await shot(
        student,
        name,
        "Category navigation and matching approved events.",
      );
    }
    await student.goto("/");
    await student.getByLabel("Search events").fill("Meridian");
    await expect(
      student.getByRole("list", { name: "Suggestions" }),
    ).toBeVisible();
    await shot(
      student,
      "Autocomplete",
      "Visible title suggestions for a partial MUN query.",
    );
    await student.getByLabel("Search events").press("Escape");
    await expect(student.getByRole("list", { name: "Suggestions" })).toBeHidden();
    await expect(student.getByLabel("Search events")).toHaveValue("Meridian");
    await student.getByLabel("Host city").fill("Pune");
    await student.getByRole("button", { name: "Filters", exact: true }).click();
    await student.getByLabel("Event format").selectOption("physical");
    await student.getByText("Apply filters").click();
    await expect(student).toHaveURL(
      ({ searchParams }) =>
        searchParams.get("q") === "Meridian" &&
        searchParams.get("city") === "Pune" &&
        searchParams.get("event_format") === "physical",
    );
    await expect(cards(student)).toContainText("Meridian MUN");
    await shot(
      student,
      "Combined search",
      "Meridian, Pune and physical events.",
    );
    await cards(student).getByRole("link", { name: "Meridian MUN" }).click();
    await expect(
      student.getByRole("heading", { name: "Meridian MUN" }),
    ).toBeVisible();
    await expect(
      student.getByText(/United Nations Security Council/).first(),
    ).toBeVisible();
    await shot(
      student,
      "Event detail",
      "Public program, committee and agenda.",
    );
    await student.goto("/?q=zzxxyyqqvv");
    await expect(student.getByText(/No events found/)).toBeVisible();
    await shot(
      student,
      "Empty search",
      "Recovery from a query with no matches.",
    );
    // Only this disposable browser context sees a synthetic campus position.
    await student.goto("/");
    // The internal HTTP origin cannot request real device location. Provide
    // a single fictional position on this document only. The response is live.
    await student.evaluate(() =>
      Object.defineProperty(navigator, "geolocation", {
        configurable: true,
        value: {
          getCurrentPosition: (success: (v: unknown) => void) =>
            success({ coords: { latitude: 18.52, longitude: 73.85 } }),
        },
      }),
    );
    await student.getByRole("button", { name: "Nearby", exact: true }).click();
    await expect(cards(student)).toContainText("0.0 km");
    await shot(
      student,
      "Nearby",
      "Synthetic Pune campus location with a 25 km radius.",
    );

    await student.goto("/artists/nova-tide");
    await expect(
      student.getByRole("button", { name: "Unfollow artist" }),
    ).toBeVisible();
    await expect(
      student.getByText("Pulse · College DJ night", { exact: true }),
    ).toBeVisible();
    await shot(
      student,
      "Artist profile",
      "Verified performer with an announced appearance.",
    );
    await student.goto("/preferences");
    await expect(student.getByText("Nova Tide", { exact: true })).toBeVisible();
    await expect(
      student.getByText("River College", { exact: true }),
    ).toBeVisible();
    await shot(
      student,
      "Interests and follows",
      "Hackathons, followed artists and followed institutions.",
    );
    await student.goto("/?sort=recommended");
    await expect(
      student.getByText(/Matches your interest in Hackathons/).first(),
    ).toBeVisible();
    await shot(student, "Recommendations", "Reasons for recommended events.");
    await student.goto("/saved");
    await expect(cards(student)).toContainText("Pulse");
    await shot(student, "Saved events", "The visitor’s private saved list.");
    await student.goto("/dashboard/security");
    await expect(student.getByText(/This device/)).toBeVisible();
    await shot(
      student,
      "Sessions",
      "Current session indicator with password fields masked.",
    );
    await organizer.goto("/organizer");
    await expect(
      organizer.getByRole("link", { name: "Create event" }),
    ).toBeVisible();
    await organizer.locator(".site-nav summary").click();
    await expect(
      organizer.locator(".site-nav").getByText("Organizer", { exact: true }),
    ).toBeVisible();
    await shot(
      organizer,
      "Organizer navigation",
      "Organizer workspace and available role actions.",
    );
  }
  writeFileSync("/gallery/captures.json", JSON.stringify(entries));
}
