"""DB-layer tests bypass HTTP validation to exercise PostgreSQL's last line of defence."""
import uuid
import pytest
from sqlalchemy import select,inspect
from sqlalchemy.exc import IntegrityError
from app.db.session import Session,engine
from app.db.models import User,Membership,MembershipRole,StudentEnrollment,Role

async def rejected(entity,code):
    # A fresh transaction is essential: PostgreSQL aborts a transaction after an
    # integrity error. Exiting begin() rolls it back before later assertions.
    with pytest.raises(IntegrityError) as captured:
        async with Session.begin() as db:
            db.add(entity)
            await db.flush()
    assert getattr(captured.value.orig,'sqlstate',None)==code

async def test_not_null_and_controlled_values(client):
    await rejected(User(first_name=None,last_name='Student',email='null@example.org'), '23502')
    await rejected(User(first_name='Test',last_name='Student',email='status@example.org',status='invented'), '23514')
    await rejected(User(first_name='Test',last_name='Student',email='UPPER@example.org'), '23514')
    async with Session() as db:
        assert not (await db.scalars(select(User))).all()

async def test_email_unique_constraint(client):
    async with Session.begin() as db:
        db.add(User(first_name='Test',last_name='Student',email='unique@example.org'))
    await rejected(User(first_name='Other',last_name='Student',email='unique@example.org'), '23505')
    async with Session() as db:
        assert len((await db.scalars(select(User))).all())==1

async def test_foreign_key_and_composite_constraints(client,tenants):
    await rejected(StudentEnrollment(membership_id=uuid.uuid4()), '23503')
    async with Session() as db:
        existing=await db.get(Membership,tenants['student'])
        user_id,institution_id=existing.user_id,existing.institution_id
        student=await db.scalar(select(Role).where(Role.name=='student'))
    await rejected(Membership(user_id=user_id,institution_id=institution_id), '23505')
    await rejected(MembershipRole(membership_id=existing.id,role_id=student.id), '23505')

async def test_schema_inventory_and_column_contract(client):
    expected={'users','roles','permissions','role_permissions','institutions','institution_memberships',
        'membership_roles','platform_user_roles','student_profiles','student_enrollments','auth_identities',
        'refresh_tokens','email_verification_tokens','password_reset_tokens','verification_requests','audit_logs'}
    # The original brief calls these 17 tables; there are actually 16 named business
    # tables in its list. Assert names, not a misleading historical numeric count.
    async with engine.connect() as db:
        def examine(connection):
            schema=inspect(connection)
            assert set(schema.get_table_names())==expected|{'saved_events','user_interests','artist_followers','institution_followers',
                'event_artists','stages','artist_performances','artists','genres','artist_genres','alembic_version','categories','venues','events','event_categories','event_approval_requests',
                'event_organizers','event_schedules','event_eligibility','event_allowed_institutions','event_media','event_invitations'}
            columns={c['name']:c for c in schema.get_columns('users')}
            assert columns['first_name']['nullable'] is False
            assert columns['password_hash']['nullable'] is True
            assert columns['created_at']['type'].timezone is True
            assert set(schema.get_pk_constraint('membership_roles')['constrained_columns'])=={'membership_id','role_id'}
            assert any(i['name']=='uq_users_email_lower' and i['unique'] for i in schema.get_indexes('users'))
            foreign=schema.get_foreign_keys('student_enrollments')
            assert any(f['referred_table']=='institution_memberships' and f['constrained_columns']==['membership_id'] for f in foreign)
        await db.run_sync(examine)

async def test_performance_composite_references(client,tenants):
    from test_program import artist,make,hall,setup
    from app.modules.artists.models import Performance,ArtistGenre
    from sqlalchemy.exc import IntegrityError
    from app.db.session import Session
    from uuid import UUID
    import pytest

    a=await artist(client,tenants)
    v=await hall(tenants)
    id,body=await make(client,tenants)
    p=await setup(client,id,body,a,v)
    foreign,_=await make(client,tenants,title="Another stage")
    # All component UUIDs exist. The database must also enforce their shared event.
    p.pop("version")
    for obj,code in [(Performance(event_id=UUID(foreign),**p),"23503"),
                     (ArtistGenre(artist_id=UUID(a["id"]),genre_id=UUID(a["genres"][0]["id"])),"23505")]:
        with pytest.raises(IntegrityError) as exc:
            async with Session.begin() as db:
                db.add(obj)
        assert exc.value.orig.sqlstate==code
