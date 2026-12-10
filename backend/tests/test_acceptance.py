"""Security regression tests against migrated, isolated PostgreSQL."""
import asyncio
import re
from datetime import timedelta
import jwt
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, update, text, inspect
from app.main import app, attempts
from app.core.security import now, digest, hasher
from app.core.config import settings, Settings
from app.core.testing import require_test_database
from app.db.session import Session, engine
from app.db.models import (User, RefreshToken, EmailVerificationToken, PasswordResetToken,
    Institution, Membership, Role, Permission, RolePermission, MembershipRole, PlatformUserRole)
from tests_support import post, register_login

@pytest.fixture
async def signed(client):
    await register_login(client)
    return client

async def test_invalid_inputs_and_anonymous_access(client):
    assert (await client.get('/api/v1/users/me')).status_code == 401
    assert (await client.patch('/api/v1/users/me',json={'first_name':'Hack','last_name':'User'})).status_code == 401
    for data in [dict(email='invalid', password='short'), dict(email='valid@example.org', password='123456789012')]:
        assert (await post(client,'/auth/register',{'first_name':'Test','last_name':'User',**data})).status_code == 422
    assert (await post(client,'/auth/register',{'first_name':'Test','last_name':'User','email':'test@example.org','password':'valid-password-123','roles':['platform_admin']})).status_code == 422

async def test_verification_single_use_and_privacy(client,caplog):
    await register_login(client,verify_email=False)
    denied=await post(client,'/institutions',{'name':'New College','slug':'new-college','institution_type':'college'})
    assert denied.status_code == 403
    smtp=app.state.test_smtp
    content=smtp.call_args.args[0].get_content()
    token=re.search(r'#token=(\S+)',content)[1]
    assert (await post(client,'/auth/verify-email',{'token':token})).status_code == 200
    assert (await post(client,'/auth/verify-email',{'token':token})).status_code == 400
    response=await client.get('/api/v1/users/me')
    assert response.status_code == 200 and response.json()['email_verified_at']
    for secret in ('password_hash','date_of_birth','refresh_token','token_hash'):
        assert secret not in response.json()
    assert token not in caplog.text and 'acceptance-password-123' not in caplog.text
    async with Session() as db:
        rows=(await db.scalars(select(EmailVerificationToken))).all()
        assert rows[0].token_hash==digest(token) and rows[0].token_hash!=token

async def test_forgot_password_generic_and_reset_revokes_sessions(signed):
    client=signed
    first=await post(client,'/auth/forgot-password',{'email':'student@example.org'})
    token=re.search(r'#token=(\S+)',app.state.test_smtp.call_args.args[0].get_content())[1]
    second=await post(client,'/auth/forgot-password',{'email':'unknown@example.org'})
    assert first.json()==second.json() and first.status_code==202
    async with Session() as db:
        row=await db.scalar(select(PasswordResetToken))
        assert row.token_hash==digest(token)
    assert (await post(client,'/auth/reset-password',{'token':token,'password':'replacement-password-123'})).status_code==200
    assert (await client.get('/api/v1/users/me')).status_code==401
    assert (await post(client,'/auth/reset-password',{'token':token,'password':'replacement-password-123'})).status_code==400
    assert (await post(client,'/auth/login',{'email':'student@example.org','password':'acceptance-password-123'})).status_code==401
    assert (await post(client,'/auth/login',{'email':'student@example.org','password':'replacement-password-123'})).status_code==200

async def test_password_change_revokes_all_sessions(signed):
    assert (await post(signed,'/users/me/change-password',{'current_password':'wrong','password':'replacement-password-123'})).status_code==400
    assert (await post(signed,'/users/me/change-password',{'current_password':'acceptance-password-123','password':'replacement-password-123'})).status_code==200
    assert (await signed.get('/api/v1/users/me')).status_code==401
    assert (await post(signed,'/auth/refresh')).status_code==401

async def test_expired_access_and_refresh(signed):
    claims=jwt.decode(signed.cookies['access_token'],settings().jwt_secret,algorithms=['HS256'])
    claims['exp']=now()-timedelta(minutes=1)
    signed.cookies.set('access_token',jwt.encode(claims,settings().jwt_secret,algorithm='HS256'),domain='test.local',path='/')
    assert (await signed.get('/api/v1/users/me')).status_code==401
    assert (await post(signed,'/auth/refresh')).status_code==200
    assert (await signed.get('/api/v1/users/me')).status_code==200
    async with Session.begin() as db:
        await db.execute(update(RefreshToken).values(expires_at=now()-timedelta(seconds=1)))
    assert (await post(signed,'/auth/refresh')).status_code==401

async def test_concurrent_refresh_is_strict_reuse_detection(signed):
    cookies=dict(signed.cookies)
    async def request():
        async with AsyncClient(transport=ASGITransport(app=app),base_url='http://test',cookies=cookies) as c:
            return await post(c,'/auth/refresh')
    responses=await asyncio.gather(request(),request())
    assert sorted(r.status_code for r in responses)==[200,401]
    winner=next(r for r in responses if r.status_code==200)
    async with AsyncClient(transport=ASGITransport(app=app),base_url='http://test',cookies=dict(winner.cookies)) as c:
        assert (await c.get('/api/v1/users/me')).status_code==401
    async with Session() as db:
        assert all(r.revoked_at for r in (await db.scalars(select(RefreshToken))).all())

async def test_logout_revokes_family_and_clears_cookies(signed):
    old=dict(signed.cookies)
    response=await post(signed,'/auth/logout')
    assert response.status_code==200
    assert not signed.cookies.get('access_token') and not signed.cookies.get('refresh_token')
    async with AsyncClient(transport=ASGITransport(app=app),base_url='http://test',cookies=old) as c:
        assert (await c.get('/api/v1/users/me')).status_code==401
        assert (await post(c,'/auth/refresh')).status_code==401

async def test_session_owner_and_revocation(signed):
    rows=(await signed.get('/api/v1/users/me/sessions')).json()
    assert len(rows)==1 and set(rows[0])=={'id','created_at','expires_at'}
    id=rows[0]['id']
    # A second user may not delete the first user's session.
    async with AsyncClient(transport=ASGITransport(app=app),base_url='http://test') as other:
        await register_login(other,email='other@example.org')
        assert (await other.delete('/api/v1/users/me/sessions/'+id,headers={'X-CSRF-Token':other.cookies['csrf_token']})).status_code==404
    assert (await signed.delete('/api/v1/users/me/sessions/'+id,headers={'X-CSRF-Token':signed.cookies['csrf_token']})).status_code==200
    assert (await signed.get('/api/v1/users/me')).status_code==401

async def test_csrf_protection(signed):
    body={'first_name':'Updated','last_name':'Student'}
    assert (await signed.patch('/api/v1/users/me',json=body)).status_code==403
    assert (await signed.patch('/api/v1/users/me',json=body,headers={'X-CSRF-Token':'incorrect'})).status_code==403
    headers={'X-CSRF-Token':signed.cookies['csrf_token'],'Origin':'https://attacker.invalid'}
    assert (await signed.patch('/api/v1/users/me',json=body,headers=headers)).status_code==403
    headers['Origin']=settings().frontend_url
    assert (await signed.patch('/api/v1/users/me',json=body,headers=headers)).status_code==200
    assert (await signed.post('/api/v1/auth/login',json={'email':'student@example.org','password':'acceptance-password-123'},headers={'Sec-Fetch-Site':'cross-site'})).status_code==403

async def test_rate_limit_and_generic_credentials(client):
    unknown=await post(client,'/auth/login',{'email':'unknown@example.org','password':'wrong'})
    assert unknown.status_code==401
    for _ in range(19):
        assert (await post(client,'/auth/login',{'email':'unknown@example.org','password':'wrong'})).status_code==401
    assert (await post(client,'/auth/login',{'email':'unknown@example.org','password':'wrong'})).status_code==429

async def test_production_cookie_attributes(client,monkeypatch):
    await register_login(client)
    monkeypatch.setattr(settings(),'app_env','production')
    response=await post(client,'/auth/login',{'email':'student@example.org','password':'acceptance-password-123'})
    cookies=response.headers.get_list('set-cookie')
    assert len(cookies)==3
    for cookie in cookies:
        assert 'Secure' in cookie and 'SameSite=lax' in cookie and 'Path=/' in cookie
        if cookie.startswith(('access_token=','refresh_token=')): assert 'HttpOnly' in cookie

async def test_suspended_user_cannot_use_existing_session(signed):
    async with Session.begin() as db:
        await db.execute(update(User).values(status='suspended'))
    assert (await signed.get('/api/v1/users/me')).status_code==401
    assert (await post(signed,'/auth/refresh')).status_code==401
    assert (await post(signed,'/auth/login',{'email':'student@example.org','password':'acceptance-password-123'})).status_code==401

async def test_expired_verification_and_reset_links(client):
    await register_login(client,verify_email=False)
    token=re.search(r'#token=(\S+)',app.state.test_smtp.call_args.args[0].get_content())[1]
    async with Session.begin() as db:
        await db.execute(update(EmailVerificationToken).values(expires_at=now()-timedelta(seconds=1)))
    assert (await post(client,'/auth/verify-email',{'token':token})).status_code==400
    await post(client,'/auth/forgot-password',{'email':'student@example.org'})
    token=re.search(r'#token=(\S+)',app.state.test_smtp.call_args.args[0].get_content())[1]
    async with Session.begin() as db:
        await db.execute(update(PasswordResetToken).values(expires_at=now()-timedelta(seconds=1)))
    assert (await post(client,'/auth/reset-password',{'token':token,'password':'replacement-password-123'})).status_code==400

async def test_google_disabled_without_credentials(client):
    assert (await client.get('/api/v1/auth/google')).status_code==503
    assert (await client.get('/api/v1/auth/google/callback')).status_code==503

@pytest.mark.parametrize('url',['postgresql+asyncpg://localhost/campus','sqlite:///campus_test','postgresql+asyncpg://localhost/test_campus',''])
def test_database_guard_rejects_unsafe_targets(url):
    with pytest.raises(RuntimeError):
        require_test_database(url)

async def test_migration_roundtrip_and_metadata(client):
    from conftest import migration
    await engine.dispose()
    await migration(('downgrade','base'))
    async with engine.connect() as db:
        names=await db.run_sync(lambda c:inspect(c).get_table_names())
        assert names==['alembic_version']
    await engine.dispose()
    await migration(('upgrade','head'))
    async with Session() as db:
        assert len((await db.scalars(select(Role))).all())==6
        assert len((await db.scalars(select(Permission))).all())==2
    from alembic.migration import MigrationContext
    from alembic.autogenerate import compare_metadata
    from app.db.base import Base
    async with engine.connect() as db:
        diffs=await db.run_sync(lambda c:compare_metadata(MigrationContext.configure(c),Base.metadata))
    assert diffs==[]

async def test_concurrent_case_insensitive_registration(client):
    body={'first_name':'Test','last_name':'Student','email':'Race@example.org','password':'acceptance-password-123'}
    async def register(email):
        async with AsyncClient(transport=ASGITransport(app=app),base_url='http://test') as c:
            return await post(c,'/auth/register',{**body,'email':email})
    responses=await asyncio.gather(register('Race@example.org'),register('race@example.org'))
    assert all(r.status_code==202 for r in responses)
    assert responses[0].json()==responses[1].json()
    async with Session() as db:
        assert len((await db.scalars(select(User))).all())==1
    assert app.state.test_smtp.call_count==1

async def test_smtp_failure_rolls_back_and_redacts_errors(client):
    app.state.test_smtp.side_effect=OSError('private SMTP context')
    result=await post(client,'/auth/register',{'first_name':'Test','last_name':'Student','email':'smtp@example.org','password':'acceptance-password-123'})
    assert result.status_code==503
    assert 'private SMTP context' not in result.text
    async with Session() as db:
        assert not await db.scalar(select(User).where(User.email=='smtp@example.org'))

@pytest.mark.parametrize('endpoint',['/auth/register','/auth/forgot-password'])
async def test_registration_and_reset_rate_limits(client,endpoint):
    body={'email':'limited@example.org'}
    if endpoint.endswith('register'):
        body.update(first_name='Fictional',last_name='Student',password='acceptance-password-123')
    for _ in range(20):
        assert (await post(client,endpoint,body)).status_code==202
    assert (await post(client,endpoint,body)).status_code==429

async def test_invalid_access_signature(client):
    client.cookies.set('access_token','invalid.signed.token')
    assert (await client.get('/api/v1/users/me')).status_code==401

async def test_google_state_rejected_before_external_exchange(client,monkeypatch):
    monkeypatch.setattr(settings(),'google_client_id','test-client')
    monkeypatch.setattr(settings(),'google_client_secret','test-secret')
    response=await client.get('/api/v1/auth/google',follow_redirects=False)
    assert response.status_code==307 and 'code_challenge_method=S256' in response.headers['location']
    assert 'HttpOnly' in response.headers['set-cookie']
    assert (await client.get('/api/v1/auth/google/callback?state=incorrect&code=unused')).status_code==400

@pytest.mark.parametrize('secret',['replace-with-at-least-32-random-characters','test-only-secret-with-more-than-32-characters','local-development-secret-change-before-deploying'])
def test_production_rejects_placeholder_secrets(secret):
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        Settings(_env_file=None,app_env='production',database_url='postgresql+asyncpg://localhost/campus',jwt_secret=secret,frontend_url='https://campus.example.org')

@pytest.mark.parametrize('path,body',[
    ('/auth/logout',None),
    ('/users/me/change-password',{'current_password':'acceptance-password-123','password':'replacement-password-123'}),
    ('/users/me/deactivate',None),
])
async def test_revocation_serializes_with_concurrent_refresh(signed,path,body):
    cookies=dict(signed.cookies)
    async def action(endpoint,payload=None):
        async with AsyncClient(transport=ASGITransport(app=app),base_url='http://test',cookies=cookies) as c:
            return await post(c,endpoint,payload)
    revoked,refreshed=await asyncio.gather(action(path,body),action('/auth/refresh'))
    assert revoked.status_code==200
    assert refreshed.status_code in (200,401)
    async with Session() as db:
        assert all(r.revoked_at for r in (await db.scalars(select(RefreshToken))).all())
