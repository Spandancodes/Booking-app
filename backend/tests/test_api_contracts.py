import pytest
import jwt
from datetime import timedelta
from sqlalchemy import select,func
from app.db.session import Session
from app.db.models import User,EmailVerificationToken,RefreshToken
from app.core.security import now,verify
from app.core.config import settings
from tests_support import post,register_login

async def test_registration_storage_and_redacted_response(client):
    body=dict(first_name='Fictional',last_name='Student',email='MixedCase@example.org',password='acceptance-password-123')
    response=await post(client,'/auth/register',body)
    assert response.status_code==202 and set(response.json())=={'message'}
    async with Session() as db:
        row=await db.scalar(select(User))
        assert row.email=='mixedcase@example.org'
        assert row.password_hash!=body['password'] and verify(body['password'],row.password_hash)
        assert await db.scalar(select(func.count()).select_from(EmailVerificationToken))==1
    duplicate=await post(client,'/auth/register',{**body,'email':'mixedcase@example.org'})
    assert duplicate.status_code==202 and duplicate.json()==response.json()

@pytest.mark.parametrize('missing',['email','password','first_name','last_name'])
async def test_required_registration_fields_leave_database_unchanged(client,missing):
    body=dict(first_name='Fictional',last_name='Student',email='missing@example.org',password='acceptance-password-123')
    del body[missing]
    assert (await post(client,'/auth/register',body)).status_code==422
    async with Session() as db:
        assert not await db.scalar(select(User))

async def test_rejected_csrf_does_not_mutate_profile(client):
    await register_login(client)
    before=(await client.get('/api/v1/users/me')).json()
    for headers in [{},{'X-CSRF-Token':'tampered'},{'X-CSRF-Token':client.cookies['csrf_token'],'Origin':'https://attacker.invalid'}]:
        response=await client.patch('/api/v1/users/me',json={'first_name':'Attacker','last_name':'Changed'},headers=headers)
        assert response.status_code==403
        assert (await client.get('/api/v1/users/me')).json()==before
    # A positive control proves that rejection was CSRF-specific, not a dead route.
    assert (await client.patch('/api/v1/users/me',json={'first_name':'Updated','last_name':'Student'},headers={'X-CSRF-Token':client.cookies['csrf_token'],'Origin':settings().frontend_url})).status_code==200
    async with Session() as db:
        assert (await db.scalar(select(User))).first_name=='Updated'

async def test_cookie_lifetime_and_scope(client):
    await register_login(client)
    response=await post(client,'/auth/login',{'email':'student@example.org','password':'acceptance-password-123'})
    cookies=response.headers.get_list('set-cookie')
    assert len(cookies)==3
    for cookie in cookies:
        assert 'Path=/' in cookie and 'Domain=' not in cookie and 'SameSite=lax' in cookie
        assert 'expires=' in cookie.lower()
        expected=settings().jwt_access_token_expire_minutes*60 if cookie.startswith('access_token=') else settings().jwt_refresh_token_expire_days*86400
        assert f'Max-Age={expected}' in cookie

@pytest.mark.parametrize('token',['x','random-but-not-issued-'*3])
async def test_unknown_refresh_is_rejected_without_creation(client,token):
    client.cookies.set('refresh_token',token)
    client.cookies.set('csrf_token','test-csrf')
    assert (await post(client,'/auth/refresh')).status_code==401
    async with Session() as db:
        assert not await db.scalar(select(RefreshToken))

async def test_signed_malformed_session_claim_returns_401(client):
    await register_login(client)
    claims=jwt.decode(client.cookies['access_token'],settings().jwt_secret,algorithms=['HS256'])
    claims['sid']=[]
    client.cookies.set('access_token',jwt.encode(claims,settings().jwt_secret,algorithm='HS256'),domain='test.local',path='/')
    assert (await client.get('/api/v1/users/me')).status_code==401
