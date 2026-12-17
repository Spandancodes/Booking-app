"""Fictional catalogue for the Phase 3 test stack only."""

import asyncio
from datetime import timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select, text

from app.core.config import settings
from app.core.security import now
from app.core.testing import require_test_database
from app.db.models import (
    ApprovalRequest,
    Artist,
    ArtistGenre,
    Category,
    Event,
    EventCategory,
    Genre,
    Institution,
    User,
    Venue,
)
from app.db.session import Session
from app.modules.artists.models import Billing
from app.modules.artists.program import Details
from app.modules.events.lifecycle import fingerprint
from app.modules.events.policy import slugify

catalog = [
    (
        "Pulse · College DJ night",
        "DJ nights",
        "entertainment",
        {"Show format": "Techno set", "Entry requirements": "Campus ID"},
    ),
    ("Paper Lanterns Live", "Live concerts", "general", {}),
    (
        "Meridian MUN",
        "Model United Nations",
        "mun",
        {
            "Committees": "United Nations Security Council",
            "Agenda": "Ocean stewardship",
            "Rules of procedure": "Standard",
        },
    ),
    (
        "Circuit Sprint",
        "Hackathons",
        "hackathon",
        {
            "Tracks": "Robotics hackathon",
            "Submission format": "Demo",
            "Judging criteria": "Design",
        },
    ),
    (
        "Varsity Cup",
        "Sports tournaments",
        "sports",
        {
            "Discipline": "Football tournament",
            "Match format": "League",
            "Equipment": "Boots",
        },
    ),
    (
        "City Run",
        "Marathons",
        "marathon",
        {"Distance (km)": "10", "Route": "Campus", "Cutoff (minutes)": "120"},
    ),
    (
        "Data Lab",
        "Workshops",
        "academic",
        {
            "Subject": "Python workshop",
            "Assessment format": "Practice",
            "Permitted materials": "Laptop",
        },
    ),
    (
        "Math Olympiad",
        "Academic competitions",
        "academic",
        {
            "Subject": "Algebra",
            "Assessment format": "Quiz",
            "Permitted materials": "Paper",
        },
    ),
    (
        "Museum Field Trip",
        "Field trips and excursions",
        "excursion",
        {
            "Destination": "Museum",
            "Transport": "PrivateCoach",
            "Supervision plan": "Mentors",
            "Return arrangements": "PrivateStop",
        },
    ),
    (
        "Kaleidoscope · College cultural festival",
        "College cultural festivals",
        "general",
        {},
    ),
    (
        "Ecology conference",
        "Seminars",
        "academic",
        {
            "Subject": "Climate",
            "Assessment format": "Discussion",
            "Permitted materials": "Notes",
        },
    ),
    ("Secret rehearsal", "Theatre", "general", {}),
]


summit_catalog = [
    (
        "Resonance · College techno festival",
        "EDM festivals",
        "entertainment",
        {"Show format": "Electronic music showcase", "Entry requirements": "Photo ID"},
    ),
    ("The Assembly · Public speaking", "Debates", "general", {}),
    ("Robotics and AI competition", "Technology festivals", "general", {}),
    (
        "Lake Loop",
        "Marathons",
        "marathon",
        {"Distance (km)": "5", "Route": "University circuit", "Cutoff (minutes)": "75"},
    ),
    (
        "Coding workshop",
        "Workshops",
        "academic",
        {
            "Subject": "Software design",
            "Assessment format": "Lab",
            "Permitted materials": "Laptop",
        },
    ),
    (
        "Intercollege relay",
        "Athletics",
        "sports",
        {"Discipline": "Athletics", "Match format": "Relay", "Equipment": "Baton"},
    ),
]


def festival_poster(event, organizer):
    """Original, deterministic poster fixture for the isolated preview."""
    from io import BytesIO

    from PIL import Image, ImageDraw, ImageFont

    from app.modules.events.configuration import Media
    from app.modules.events.media import store
    from app.modules.events.storage import checksum, validate

    image = Image.new("RGB", (1080, 600), "#1c1242")
    draw = ImageDraw.Draw(image)
    for i in range(28):
        x = 565 + 15 * i
        draw.ellipse(
            (x, 80 - i * 6, x + 240, 510 + i * 6),
            outline="#ffbe7c" if i % 3 else "#e36cb3",
            width=6,
        )
    for y, size, label in [
        (78, 31, "RIVER COLLEGE"),
        (194, 72, "Kaleidoscope"),
        (290, 52, "Cultural festival"),
        (465, 28, "RIVER AMPHITHEATRE"),
    ]:
        draw.text(
            (50, y), label, fill="#fff1c2", font=ImageFont.load_default(size=size)
        )
    stream = BytesIO()
    image.save(stream, format="PNG")
    data = validate(stream.getvalue(), "poster", "image/png", "festival.png")
    return Media(
        event_id=event.id,
        uploaded_by=organizer,
        storage_key=store.save(data),
        media_type="poster",
        checksum=checksum(data),
        content_type="image/png",
        size_bytes=len(data),
        display_order=0,
    )


async def populate(db, host, organizer, reviewer, days=1, preview=False, summit=False):
    if settings().app_env != "test":
        raise RuntimeError("Test environment required")
    require_test_database(settings().database_url)
    entries = summit_catalog if summit else catalog
    if await db.scalar(
        select(Event.id).where(
            Event.institution_id == host.id, Event.slug == slugify(entries[0][0])
        )
    ):
        return
    venue = Venue(
        institution_id=host.id,
        name="Lake Pavilion" if summit else "River Amphitheatre",
        latitude=12.97 if summit else 18.52,
        longitude=77.59 if summit else 73.85,
        capacity=500,
    )
    artist = Artist(
        name="Orchid Echo" if summit else "Nova Tide",
        slug="orchid-echo" if summit else "nova-tide",
        institution_id=host.id,
        created_by=organizer,
        artist_type="dj",
        biography="Fictional campus DJ",
        status="verified",
        version=1,
    )
    db.add_all([venue, artist])
    await db.flush()
    genre = await db.scalar(
        select(Genre).where(Genre.name == ("EDM" if summit else "Techno"))
    )
    db.add(ArtistGenre(artist_id=artist.id, genre_id=genre.id))
    start = now() + timedelta(days=days)
    if summit and days < 7:
        local = now().astimezone(ZoneInfo("Asia/Kolkata"))
        # Always in the current local weekend, including Sunday evenings.
        stop = (local + timedelta(days=7 - local.weekday())).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        start = max(stop - timedelta(hours=30), local + (stop - local) / 2)
    events = []
    for n, (title, category, kind, details) in enumerate(entries):
        config = Details(
            version=1, kind=kind, details=details, audience="all_ages"
        ).model_dump(exclude={"version"})
        e = Event(
            title=title,
            slug=slugify(title),
            institution_id=host.id,
            created_by=organizer,
            venue_id=venue.id,
            short_description="Student showcase",
            description={
                "Meridian MUN": "A student diplomacy conference.",
                "Ecology conference": "Research on wetlands and coastal systems.",
            }.get(title, f"A fictional event at {venue.name}."),
            registration_mode="team" if summit and n == 2 else "individual",
            minimum_team_size=2 if summit and n == 2 else None,
            maximum_team_size=4 if summit and n == 2 else None,
            program_config=config,
            visibility="private" if title == "Secret rehearsal" else "public",
            start_at=start + timedelta(days=n),
            end_at=start + timedelta(days=n, hours=2),
        )
        db.add(e)
        await db.flush()
        db.add(
            EventCategory(
                event_id=e.id,
                category_id=await db.scalar(
                    select(Category.id).where(Category.name == category)
                ),
            )
        )
        if preview and category == "College cultural festivals":
            from starlette.concurrency import run_in_threadpool

            db.add(await run_in_threadpool(festival_poster, e, organizer))
        if n == 0:
            db.add(
                Billing(
                    event_id=e.id,
                    artist_id=artist.id,
                    assigned_by=organizer,
                    billing_order=1,
                    billing_role="headliner",
                    announcement_status="announced",
                    snapshot={
                        "name": artist.name,
                        "slug": artist.slug,
                        "genres": [genre.name],
                    },
                )
            )
        await db.flush()
        digest = await fingerprint(db, e, validate=True)
        db.add(
            ApprovalRequest(
                event_id=e.id,
                requested_by=organizer,
                reviewed_by=reviewer,
                reviewed_at=now(),
                event_version=2,
                status="approved",
                content_hash=digest,
            )
        )
        e.status = "published"
        e.published_at = now()
        e.version = 4
        events.append(e)
    return events, artist


async def second_host(db, organizer, reviewer, days=1):
    host = await db.scalar(
        select(Institution).where(Institution.slug == "summit-institute")
    )
    if not host:
        host = Institution(
            name="Summit Institute",
            slug="summit-institute",
            city="Bengaluru",
            institution_type="university",
            verification_status="approved",
        )
        db.add(host)
        await db.flush()
    return await populate(db, host, organizer, reviewer, days=days, summit=True)


async def main():
    if settings().app_env != "test":
        raise RuntimeError("Test only")
    require_test_database(settings().database_url)
    async with Session.begin() as db:
        if await db.scalar(text("select current_database()")) != "campus_phase3_test":
            raise RuntimeError("Expected Phase 3")
        host = await db.scalar(
            select(Institution).where(Institution.slug == "river-college")
        )
        if not host:
            host = Institution(
                name="River College",
                slug="river-college",
                city="Pune",
                institution_type="college",
                verification_status="approved",
            )
            db.add(host)
            await db.flush()
        actors = [
            await db.scalar(select(User.id).where(User.email == role + "@example.org"))
            for role in ("producer", "reviewer")
        ]
        # Keep original acceptance journeys first on their legacy chronological page.
        import os

        preview = os.getenv("PHASE3_PREVIEW") == "1"
        await populate(db, host, *actors, days=2 if preview else 800, preview=preview)

        await second_host(db, *actors, days=1 if preview else 810)


if __name__ == "__main__":
    asyncio.run(main())
