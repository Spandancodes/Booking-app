import uuid
from app.db.session import Session,engine
from app.db.models import User
from conftest import migration

async def test_repeated_migration_preserves_existing_data(client):
    # There is only one revision. Repeated head upgrades are non-destructive;
    # a future multi-revision data migration must add its own preservation fixture.
    id=uuid.uuid4()
    async with Session.begin() as db:
        db.add(User(id=id,first_name='Migration',last_name='Sentinel',email='migration@example.org'))
    await engine.dispose()
    await migration(('upgrade','head'))
    await migration(('upgrade','head'))
    await migration(('check',))
    async with Session() as db:
        row=await db.get(User,id)
        assert (row.id,row.first_name,row.email)==(id,'Migration','migration@example.org')
