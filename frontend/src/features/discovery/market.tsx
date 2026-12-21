"use client";
import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/services/api";
import {
  Follow,
  useAccount,
  useChange,
  useOptions,
  type Option,
} from "./account";

type Card = {
  id: string;
  title: string;
  key: string;
  institution: string;
  institution_id: string;
  city: string | null;
  venue: string | null;
  categories: string[];
  event_format: string;
  start_at: string;
  performers: string[] | null;
  registration_mode: string;
  guardian_consent_required: boolean;
  minimum_age: number | null;
  maximum_age: number | null;
  poster: string | null;
  distance: number | null;
  saved: boolean;
  reasons: string[];
};
type Page = { items: Card[]; more: boolean };
type Point = { lat: number; lon: number; km: number };
const size = 12;
const domains = [
  "DJ nights",
  "Live concerts",
  "College cultural festivals",
  "Model United Nations",
  "Hackathons",
  "Sports tournaments",
  "Marathons",
  "Workshops",
  "Seminars",
  "Academic competitions",
  "Field trips and excursions",
  "Community initiatives",
];
const allowed = [
  "q",
  "city",
  "category_id",
  "artist_id",
  "genre_id",
  "institution_id",
  "start",
  "end",
  "period",
  "zone",
  "event_format",
  "audience",
  "consent",
  "participation",
  "level",
  "sort",
  "offset",
];
const sorts = [
  "relevance",
  "soon",
  "recent",
  "recommended",
  "featured",
  "trending",
];
const display = (s: string) =>
  s.charAt(0).toUpperCase() + s.slice(1).replaceAll("_", " ");
function select(
  label: string,
  name: string,
  options: (string | Option)[],
  params: URLSearchParams,
) {
  return (
    <label>
      {label}
      <select name={name} defaultValue={params.get(name) || ""}>
        <option value="">Any</option>
        {options.map((x) =>
          typeof x === "string" ? (
            <option value={x} key={x}>
              {display(x)}
            </option>
          ) : (
            <option value={x.id} key={x.id}>
              {x.name}
            </option>
          ),
        )}
      </select>
    </label>
  );
}
function QueryBox({ params }: { params: URLSearchParams }) {
  const [value, set] = useState(params.get("q") || "");
  const [term, debounce] = useState("");
  const [open, toggle] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => debounce(value.trim()), 280);
    return () => clearTimeout(timer);
  }, [value]);
  const filters = new URLSearchParams(params);
  filters.delete("offset");
  filters.set("q", term);
  const suggestions = useQuery({
    queryKey: ["discovery", "suggest", filters.toString()],
    queryFn: () =>
      api<{ key: string; title: string }[]>(
        "/discovery/suggestions?" + filters,
      ),
    enabled: open && term.length >= 2 && value.trim() === term,
  });
  return (
    <div
      className="market-query"
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) toggle(false);
      }}
    >
      <input
        type="search"
        aria-label="Search events"
        autoComplete="off"
        name="q"
        maxLength={100}
        placeholder="Events, artists, committees or topics"
        value={value}
        onChange={(e) => {
          set(e.target.value);
          toggle(true);
        }}
        onKeyDown={(e) => {
          if (e.key === "Escape" && open && term === value.trim() && suggestions.data?.length) {
            // Dismiss the suggestions before Chromium clears the search field.
            e.preventDefault();
            toggle(false);
          }
        }}
      />
      {open && term === value.trim() && !!suggestions.data?.length && (
        <ul aria-label="Suggestions">
          {suggestions.data.map((x) => (
            <li key={x.key}>
              <Link href={"/events/" + x.key}>{x.title}</Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
function Filters({
  params,
  apply,
  point,
  locate,
  fixed,
  saved,
  categories,
}: {
  params: URLSearchParams;
  apply: (p: URLSearchParams) => void;
  point?: Point;
  locate: (p?: Point) => void;
  fixed?: string;
  saved: boolean;
  categories: Option[];
}) {
  const artists = useOptions("/artists?limit=100"),
    genres = useOptions("/genres"),
    hosts = useOptions("/discovery/institutions");
  const [expanded, expand] = useState(false);
  const [error, warn] = useState(false);
  function nearby() {
    if (!navigator.geolocation) {
      warn(true);
      return;
    }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        locate({ lat: coords.latitude, lon: coords.longitude, km: 25 });
        warn(false);
      },
      () => warn(true),
      { timeout: 10000 },
    );
  }
  return (
    <form
      className="market-search"
      onSubmit={(e) => {
        e.preventDefault();
        const p = new URLSearchParams();
        for (const [key, value] of new FormData(e.currentTarget))
          if (String(value).trim()) p.set(key, String(value).trim());
        apply(p);
        expand(false);
      }}
    >
      <div className="market-bar">
        <input
          aria-label="Host city"
          name="city"
          maxLength={100}
          defaultValue={params.get("city") || ""}
          placeholder="All cities"
          list="cities"
        />
        <datalist id="cities">
          {Array.from(
            new Set(hosts.data?.map((x) => x.city).filter(Boolean)),
          ).map((city) => (
            <option key={city} value={city} />
          ))}
        </datalist>
        <QueryBox params={params} />
        <button className="market-action">Search</button>
        <button
          type="button"
          aria-expanded={expanded}
          onClick={() => expand(!expanded)}
        >
          Filters
        </button>
      </div>
      <fieldset hidden={!expanded} className="market-fields">
        {select("Category", "category_id", categories, params)}
        {!fixed &&
          select("Institution", "institution_id", hosts.data || [], params)}
        {select("Artist", "artist_id", artists.data || [], params)}
        {select("Genre", "genre_id", genres.data || [], params)}
        {select(
          "When",
          "period",
          ["today", "weekend", "week", "month"],
          params,
        )}
        <label>
          From
          <input
            type="date"
            name="start"
            defaultValue={params.get("start") || ""}
          />
        </label>
        <label>
          Through
          <input
            type="date"
            name="end"
            defaultValue={params.get("end") || ""}
          />
        </label>
        <label>
          Timezone
          <input
            name="zone"
            defaultValue={
              params.get("zone") ||
              Intl.DateTimeFormat().resolvedOptions().timeZone
            }
            list="zones"
          />
        </label>
        <datalist id="zones">
          {["Asia/Kolkata", "UTC", "America/New_York", "Europe/London"].map(
            (x) => (
              <option key={x}>{x}</option>
            ),
          )}
        </datalist>
        {select(
          "Event format",
          "event_format",
          ["physical", "hybrid", "online"],
          params,
        )}
        {select(
          "Education",
          "level",
          ["school", "college", "university"],
          params,
        )}
        {select(
          "Participation",
          "participation",
          ["individual", "team"],
          params,
        )}
        {select(
          "Audience",
          "audience",
          ["all_ages", "supervised", "standard", "age_restricted"],
          params,
        )}
        {select(
          "Guardian consent",
          "consent",
          [
            { id: "true", name: "Required" },
            { id: "false", name: "Not required" },
          ],
          params,
        )}
        {!saved && select("Sort by", "sort", sorts, params)}
        <p>
          Filters describe event requirements. Check eligibility on the event
          page.
        </p>
        <button className="market-action">Apply filters</button>
        <button
          type="button"
          onClick={() => {
            locate();
            apply(new URLSearchParams());
            expand(false);
          }}
        >
          Clear all
        </button>
      </fieldset>
      <div className="market-quick">
        <button type="button" onClick={point ? () => locate() : nearby}>
          {point ? "Stop using location" : "Nearby"}
        </button>
        {point && (
          <select
            aria-label="Radius"
            value={point.km}
            onChange={(e) => locate({ ...point, km: Number(e.target.value) })}
          >
            {[5, 10, 25, 50, 100].map((n) => (
              <option key={n} value={n}>
                {n} km
              </option>
            ))}
          </select>
        )}
        {["today", "weekend", "week", "month"].map((value) => (
          <button
            key={value}
            type="button"
            aria-pressed={params.get("period") === value}
            onClick={() => {
              const p = new URLSearchParams(params);
              if (p.get("period") === value) p.delete("period");
              else p.set("period", value);
              if (!p.has("zone"))
                p.set("zone", Intl.DateTimeFormat().resolvedOptions().timeZone);
              apply(p);
            }}
          >
            {value === "today" ? "Today" : "This " + value}
          </button>
        ))}
        {error && (
          <p role="alert">Location unavailable. Enter a city instead.</p>
        )}
      </div>
    </form>
  );
}
export function EventCard({
  item,
  account,
  explain,
  zone,
}: {
  item: Card;
  account?: string;
  explain: boolean;
  zone?: string;
}) {
  const action = useChange();
  const [broken, fail] = useState(false);
  const date = new Date(item.start_at);
  const label = item.categories?.[0] || "Campus event";
  const tone = Array.from(label).reduce((n, x) => n + x.charCodeAt(0), 0) % 6;
  return (
    <article className="market-card">
      <div className={"market-art tone-" + tone}>
        {item.poster && !broken ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            alt=""
            src={`/api/v1/public/events/${item.id}/media/${item.poster}`}
            onError={() => fail(true)}
            loading="lazy"
          />
        ) : (
          <strong>{label}</strong>
        )}
        <span>{item.event_format}</span>
      </div>
      <div className="market-body">
        <time dateTime={item.start_at}>
          {date.toLocaleString("en-IN", {
            timeZone: zone,
            month: "short",
            day: "numeric",
            year: "numeric",
            hour: "numeric",
            minute: "2-digit",
            timeZoneName: "short",
          })}
        </time>
        <h3>
          <Link href={"/events/" + item.key}>{item.title}</Link>
        </h3>
        <p>{item.categories?.join(" · ")}</p>
        <Link href={"/institutions/" + item.institution_id}>
          {item.institution}
        </Link>
        <p>
          {[
            item.venue,
            item.city,
            item.distance != null ? item.distance.toFixed(1) + " km" : null,
          ]
            .filter(Boolean)
            .join(" · ")}
        </p>
        {!!item.performers?.length && <p>{item.performers.join(", ")}</p>}
        <p>
          {display(item.registration_mode)}
          {item.guardian_consent_required ? " · Guardian consent" : ""}
          {item.minimum_age != null ? " · Min age " + item.minimum_age : ""}
          {item.maximum_age != null ? " · Max age " + item.maximum_age : ""}
        </p>
        {explain && <p className="market-reason">{item.reasons.join(" · ")}</p>}
        {account ? (
          <button
            disabled={action.isPending}
            aria-pressed={item.saved}
            onClick={() =>
              action.mutate({ path: "saved/" + item.id, remove: item.saved })
            }
          >
            {item.saved ? "Remove from saved" : "Save event"}
          </button>
        ) : (
          <Link href="/login">Sign in to save</Link>
        )}
        {action.error && <p role="alert">Could not update saved events.</p>}
      </div>
    </article>
  );
}
function useResults(
  params: URLSearchParams,
  account?: string,
  point?: Point,
  enabled = true,
) {
  const key = params.toString();
  return useQuery({
    queryKey: ["discovery", account || "public", key, point],
    gcTime: 0,
    staleTime: 0,
    enabled,
    queryFn: () => {
      const prefix = account ? "/discovery/me" : "/discovery";
      return point
        ? api<Page>(prefix + "/nearby", "POST", {
            ...Object.fromEntries(params),
            ...point,
          })
        : api<Page>(prefix + "/search?" + key);
    },
  });
}
function Shelf({
  title,
  filter,
  account,
}: {
  title: string;
  filter: string;
  account?: string;
}) {
  const p = new URLSearchParams(filter);
  p.set("limit", "3");
  const rows = useResults(p, account);
  if (!rows.data?.items.length) return null;
  return (
    <section>
      <h2>
        <Link href={filter === "sort=saved" ? "/saved" : "/?" + filter}>
          {title} →
        </Link>
      </h2>
      <div className="market-grid">
        {rows.data.items.map((x) => (
          <EventCard key={x.id} item={x} account={account} explain={false} />
        ))}
      </div>
    </section>
  );
}
export function Market({
  saved = false,
  institution,
}: {
  saved?: boolean;
  institution?: string;
}) {
  const router = useRouter();
  const raw = useSearchParams();
  const params = new URLSearchParams();
  for (const k of allowed) {
    const v = raw.get(k);
    if (v) params.set(k, v);
  }
  const [point, setPoint] = useState<Point>();
  const user = useAccount();
  const account =
    user.data?.email_verified_at && !user.error ? user.data.id : undefined;
  const categories = useOptions("/categories?limit=100");
  const hosts = useOptions(
    "/discovery/institutions" +
      (institution ? "?id=" + encodeURIComponent(institution) : ""),
  );
  const path = saved
    ? "/saved"
    : institution
      ? "/institutions/" + institution
      : "/";
  const home = !saved && !institution && !params.size && !point;
  function apply(p: URLSearchParams, offset = 0) {
    p.delete("offset");
    if (offset) p.set("offset", String(offset));
    router.push(path + (p.size ? "?" + p : ""));
  }
  const request = new URLSearchParams(params);
  if (institution) request.set("institution_id", institution);
  if (home) request.set("sort", "recommended");
  if (saved) request.set("sort", "saved");
  else if (point) request.set("sort", "distance");
  request.set("limit", String(home ? 36 : size));
  const rows = useResults(
    request,
    account,
    point,
    !user.isPending && (!saved || !!account),
  );
  const offset = Number(params.get("offset")) || 0;
  const cat = categories.data?.find((c) => c.id === params.get("category_id"));
  const zone = params.get("zone") || undefined;
  if (saved && !account && !user.isPending)
    return (
      <Link href="/login">
        Sign in with a verified account to view saved events
      </Link>
    );
  return (
    <section className="market">
      <header className="market-hero">
        <p>Campus calendar</p>
        <h1>
          {saved
            ? "Saved events"
            : institution
              ? hosts.data?.[0]?.name || "Institution events"
              : cat?.name || "Explore campus events"}
        </h1>
        {institution && hosts.data?.[0] && (
          <Follow kind="institutions" id={institution} />
        )}
        <Filters
          key={params.toString()}
          {...{ params, apply, point, saved }}
          fixed={institution}
          categories={categories.data || []}
          locate={(p) => {
            setPoint(p);
            if (offset) apply(params);
          }}
        />
      </header>
      <div className="market-quick domain-list">
        <Link href={path}>All events</Link>
        {domains.map((d) => {
          const c = categories.data?.find((x) => x.name === d);
          const p = new URLSearchParams(params);
          p.delete("offset");
          if (c) p.set("category_id", c.id);
          return c ? (
            <Link
              key={d}
              aria-current={cat?.id === c.id ? "page" : undefined}
              href={path + "?" + p}
            >
              {d}
            </Link>
          ) : null;
        })}
      </div>
      <div className="market-quick">
        <Link href="/artists">Explore artists</Link>
        <Link href="/saved">Saved events</Link>
        <Link href="/preferences">My interests</Link>
        {!saved && (
          <>
            <Link href="/?sort=trending">Trending</Link>
            <Link href="/?sort=recent">Newly published</Link>
            <Link href="/?sort=recommended">Recommendations</Link>
          </>
        )}
        <Link href="/institutions/register">Register an institution</Link>
      </div>
      <h2>
        {home
          ? account
            ? "Picked for you"
            : "Across campus"
          : saved
            ? "Your list"
            : point
              ? "Closest first"
              : params.get("q")
                ? "Results for “" + params.get("q") + "”"
                : display(params.get("sort") || "upcoming")}
      </h2>
      {rows.isPending ? (
        <p role="status">Finding events…</p>
      ) : rows.error ? (
        <p role="alert">
          We couldn’t load events. Check filters or{" "}
          <button onClick={() => rows.refetch()}>retry</button>.
        </p>
      ) : !rows.data.items.length ? (
        <p>
          No events found. <Link href={path}>Clear filters</Link>
        </p>
      ) : (
        <>
          <div className="market-grid">
            {rows.data.items.slice(0, home ? 6 : size).map((item) => (
              <EventCard
                key={item.id}
                item={item}
                account={account}
                explain={request.get("sort") === "recommended"}
                zone={zone}
              />
            ))}
          </div>
          <div className="market-quick">
            {offset > 0 && (
              <button onClick={() => apply(params, Math.max(0, offset - size))}>
                Previous
              </button>
            )}
            {(rows.data.more || (home && rows.data.items.length > 6)) &&
              (home ? (
                <Link href="/?sort=recommended">See all picks →</Link>
              ) : (
                <button onClick={() => apply(params, offset + size)}>
                  Next page
                </button>
              ))}
          </div>
        </>
      )}
      {home && !user.isPending && (
        <>
          {account && (
            <Shelf
              title="Recently saved"
              filter="sort=saved"
              account={account}
            />
          )}
          <Shelf
            title="Trending this week"
            filter="sort=trending"
            account={account}
          />
          <Shelf
            title="This weekend"
            filter={
              "period=weekend&zone=" +
              encodeURIComponent(
                Intl.DateTimeFormat().resolvedOptions().timeZone,
              )
            }
            account={account}
          />
          <section>
            <h2>Explore by interest</h2>
            <div className="market-grid">
              {[
                [
                  "Stages & festivals",
                  "College cultural festivals",
                  "Cultural festivals",
                  "DJ nights",
                  "Live concerts",
                  "EDM festivals",
                ],
                ["Diplomacy & debate", "Model United Nations", "Debates"],
                ["Build & invent", "Hackathons", "Technology festivals"],
                [
                  "Sports & races",
                  "Sports tournaments",
                  "Marathons",
                  "Athletics",
                  "Esports",
                ],
                [
                  "Learn & compete",
                  "Workshops",
                  "Academic competitions",
                  "Seminars",
                  "Career events",
                ],
                [
                  "Beyond campus",
                  "Field trips and excursions",
                  "Community initiatives",
                ],
              ].map(([title, ...names]) => {
                const pick = rows.data?.items.find((x) =>
                  x.categories?.some((name) => names.includes(name)),
                );
                return (
                  <div className="market-domain" key={title}>
                    <h3>{title}</h3>
                    {pick && (
                      <Link
                        className="domain-pick"
                        href={"/events/" + pick.key}
                      >
                        {pick.title} →
                      </Link>
                    )}
                    <div>
                      {categories.data
                        ?.filter((x) => names.includes(x.name))
                        .map((x) => (
                          <Link key={x.id} href={"/?category_id=" + x.id}>
                            {x.name}
                          </Link>
                        ))}
                    </div>
                  </div>
                );
              })}
            </div>
          </section>
          <Shelf title="Upcoming events" filter="sort=soon" account={account} />
          <Shelf
            title="Featured festivals"
            filter="q=festival&sort=featured"
            account={account}
          />
        </>
      )}
    </section>
  );
}
