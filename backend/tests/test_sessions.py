from httpx import AsyncClient,ASGITransport
from sqlalchemy import select
from app.main import app
from app.db.session import Session
from app.db.models import RefreshToken,User
from app.core.security import digest
from tests_support import post,register_login

async def test_replay_does_not_revoke_unrelated_families(client):
    # Arrange: two sessions for one user and one session for another user.
    # Authentication and token rotation are real; only SMTP delivery is substituted.
    await register_login(client)
    old=dict(client.cookies)
    async with AsyncClient(transport=ASGITransport(app=app),base_url='http://test') as second, AsyncClient(transport=ASGITransport(app=app),base_url='http://test') as other:
        assert (await post(second,'/auth/login',{'email':'student@example.org','password':'acceptance-password-123'})).status_code==200
        await register_login(other,email='other@example.org')
        assert (await post(client,'/auth/refresh')).status_code==200
        # Act: replay an immutable pre-rotation cookie snapshot in a separate client.
        async with AsyncClient(transport=ASGITransport(app=app),base_url='http://test',cookies=old) as replay:
            assert (await post(replay,'/auth/refresh')).status_code==401
        # Assert: newest successor is invalid, independent families still work.
        assert (await client.get('/api/v1/users/me')).status_code==401
        assert (await second.get('/api/v1/users/me')).status_code==200
        assert (await post(second,'/auth/refresh')).status_code==200
        assert (await other.get('/api/v1/users/me')).status_code==200
        async with Session() as db:
            ancestor=await db.scalar(select(RefreshToken).where(RefreshToken.token_hash==digest(old['refresh_token'])))
            rows=(await db.scalars(select(RefreshToken))).all()
            affected=[r for r in rows if r.family_id==ancestor.family_id]
            assert len(affected)==2 and all(r.revoked_at for r in affected)
            assert all(not r.revoked_at for r in rows if r.family_id!=ancestor.family_id)
            assert all(r.token_hash not in (old['refresh_token'],client.cookies.get('refresh_token')) for r in rows)

async def test_selective_revocation_preserves_current_session(client):
    await register_login(client)
    initial=(await client.get('/api/v1/users/me/sessions')).json()
    assert len(initial)==1
    async with AsyncClient(transport=ASGITransport(app=app),base_url='http://test') as second:
        await post(second,'/auth/login',{'email':'student@example.org','password':'acceptance-password-123'})
        sessions=(await client.get('/api/v1/users/me/sessions')).json()
        target=next(row['id'] for row in sessions if row['id']!=initial[0]['id'])
        # Act: revoke only the second family from the first session.
        response=await client.delete('/api/v1/users/me/sessions/'+target,headers={'X-CSRF-Token':client.cookies['csrf_token']})
        assert response.status_code==200
        # DB-backed JWT validation guarantees immediate denial, not just refresh denial.
        assert (await second.get('/api/v1/users/me')).status_code==401
        assert (await post(second,'/auth/refresh')).status_code==401
        assert (await client.get('/api/v1/users/me')).status_code==200
        assert len((await client.get('/api/v1/users/me/sessions')).json())==1
