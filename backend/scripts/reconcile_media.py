"""Read-only by default. For cleanup, stop writers first and lock metadata."""

import argparse
import asyncio
import time

from sqlalchemy import select, text

from app.db.models import Media
from app.modules.artists.models import Artist
from app.db.session import Session
from app.modules.events.media import store


async def main(clean):
    async with Session.begin() as db:
        if clean:
            await db.execute(text("LOCK TABLE artists,event_media IN SHARE MODE"))
        rows = list(await db.scalars(select(Media)))
        rows.extend(await db.scalars(select(Artist).where(Artist.storage_key.is_not(None))))
        damaged = 0
        for m in rows:
            try:
                store.read(m.storage_key, m.checksum)
            except OSError:
                damaged += 1
        stale = store.orphans({m.storage_key for m in rows})
        removed = 0
        if clean:
            for key in stale:
                if time.time() - store.path(key).stat().st_mtime > 86400:
                    store.remove(key)
                    removed += 1
        print(
            dict(missing_or_corrupt=damaged, unreferenced=len(stale), removed=removed)
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline-cleanup", action="store_true")
    asyncio.run(main(parser.parse_args().offline_cleanup))
