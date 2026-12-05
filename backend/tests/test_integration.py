"""Run with TEST_DATABASE_URL pointing at an isolated database ending in _test."""
import os,asyncio,sys
from pathlib import Path
from datetime import timedelta
from unittest.mock import AsyncMock
import pytest
from sqlalchemy import select,text
from sqlalchemy.engine import make_url

@pytest.fixture
async def client(monkeypatch):
    url=os.getenv("TEST_DATABASE_URL")
    if not url: pytest.skip("TEST_DATABASE_URL is required; no development DB fallback")
    assert make_url(url).database.endswith("_test"), "Refusing destructive tests outside *_test"
    monkeypatch.setenv("DATABASE_URL",url)
    monkeypatch.setenv("JWT_SECRET","test-only-secret-with-more-than-32-characters")
    from app.core.config import settings
    settings.cache_clear()
    from app.db.session import engine
    from app.db.base import Base
    import app.db.models
    from app.main import app,attempts
    from httpx import AsyncClient,ASGITransport
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
    # Test the actual frozen migration, not metadata.create_all.
    process=await asyncio.create_subprocess_exec(sys.executable,"-m","alembic","upgrade","head",cwd=Path(__file__).resolve().parents[1],env={**os.environ,"DATABASE_URL":url,"JWT_SECRET":"test-only-secret-with-more-than-32-characters"})
    assert await process.wait()==0
    async with engine.begin() as connection:
        await connection.execute(text("DELETE FROM role_permissions"))
        await connection.execute(text("DELETE FROM roles"))
        await connection.execute(text("DELETE FROM permissions"))
    attempts.clear()
    monkeypatch.setattr("app.modules.auth.service.aiosmtplib.send",AsyncMock())
    async with AsyncClient(transport=ASGITransport(app=app),base_url="http://test") as c:
        yield c
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
    await engine.dispose()

async def post(client,path,body=None):
    return await client.post('/api/v1'+path,json=body,headers={'X-CSRF-Token':client.cookies.get('csrf_token','')})

@pytest.mark.asyncio
async def test_registration_login_rotation_and_reuse(client):
    from app.db.session import Session
    from app.db.models import User
    body=dict(first_name="Student",last_name="Example",email="Student@example.org",password="very-strong-password-123")
    assert (await post(client,'/auth/register',body)).status_code==202
    assert (await post(client,'/auth/register',body)).status_code==202
    async with Session() as db:
        users=(await db.scalars(select(User))).all()
        assert len(users)==1 and users[0].email=="student@example.org"
    assert (await post(client,'/auth/login',dict(email=body['email'],password='wrong'))).status_code==401
    assert (await post(client,'/auth/login',dict(email=body['email'],password=body['password']))).status_code==200
    assert (await client.get('/api/v1/users/me')).status_code==200
    old=client.cookies.get('refresh_token')
    assert (await post(client,'/auth/refresh')).status_code==200
    current=client.cookies.get('refresh_token')
    assert current!=old
    client.cookies.set('refresh_token',old,domain='test.local',path='/')
    assert (await post(client,'/auth/refresh')).status_code==401
    assert (await client.get('/api/v1/users/me')).status_code==401

@pytest.mark.asyncio
async def test_verification_reset_and_deactivation(client):
    from app.db.session import Session
    from app.db.models import User,EmailVerificationToken,PasswordResetToken
    from app.core.security import digest,now
    body=dict(first_name='Test',last_name='Student',email='test@example.org',password='safe-password-123')
    await post(client,'/auth/register',body)
    async with Session.begin() as db:
        user=await db.scalar(select(User))
        db.add(EmailVerificationToken(user_id=user.id,token_hash=digest('v'*40),expires_at=now()+timedelta(hours=1)))
        db.add(PasswordResetToken(user_id=user.id,token_hash=digest('r'*40),expires_at=now()+timedelta(hours=1)))
    assert (await post(client,'/auth/verify-email',{'token':'v'*40})).status_code==200
    assert (await post(client,'/auth/reset-password',{'token':'r'*40,'password':'new-password-1234'})).status_code==200
    assert (await post(client,'/auth/login',{'email':body['email'],'password':'new-password-1234'})).status_code==200
    assert (await post(client,'/users/me/deactivate')).status_code==200
    assert (await client.get('/api/v1/users/me')).status_code==401

@pytest.mark.asyncio
async def test_permission_boundaries(client):
    from app.db.session import Session
    from app.db.models import User,Institution,Membership,Role,MembershipRole,Permission,RolePermission
    from app.core.security import hasher,now
    async with Session.begin() as db:
        user=User(first_name='Admin',last_name='Example',email='admin@example.org',password_hash=hasher.hash('admin-password-123'),email_verified_at=now())
        a=Institution(name='School A',slug='a',institution_type='school',verification_status='approved')
        b=Institution(name='School B',slug='b',institution_type='school',verification_status='approved')
        role=Role(name='institution_admin');student=Role(name='student');perm=Permission(name='members.manage')
        db.add_all([user,a,b,role,student,perm]);await db.flush()
        m=Membership(user_id=user.id,institution_id=a.id,status='active');db.add(m);await db.flush()
        db.add_all([MembershipRole(membership_id=m.id,role_id=role.id),RolePermission(role_id=role.id,permission_id=perm.id)])
        aid,bid,mid=a.id,b.id,m.id
    await post(client,'/auth/login',{'email':'admin@example.org','password':'admin-password-123'})
    assert (await client.get(f'/api/v1/institutions/{aid}/members')).status_code==200
    assert (await client.get(f'/api/v1/institutions/{bid}/members')).status_code==403
    assert (await post(client,f'/memberships/{mid}/roles',{'roles':['institution_admin']})).status_code==403
    assert (await post(client,f'/memberships/{mid}/roles',{'roles':['platform_admin']})).status_code==422
    assert (await client.get('/api/v1/admin/verification-requests')).status_code==403
    assert (await post(client,'/auth/logout')).status_code==200
    assert (await client.get('/api/v1/users/me')).status_code==401

@pytest.mark.asyncio
async def test_membership_requests_approval_multiple_roles_and_institutions(client):
    from app.db.session import Session
    from app.db.models import User,Institution,Membership,Role,MembershipRole,Permission,RolePermission
    from app.core.security import hasher,now
    async with Session.begin() as db:
        student=User(first_name='Student',last_name='Example',email='learner@example.org',password_hash=hasher.hash('student-password-123'),email_verified_at=now())
        admin=User(first_name='Faculty',last_name='Example',email='reviewer@example.org',password_hash=hasher.hash('reviewer-password-123'),email_verified_at=now())
        institutions=[Institution(name=f'College {i}',slug=f'college-{i}',institution_type='college',verification_status='approved') for i in range(2)]
        roles=[Role(name=name) for name in ['student','institution_admin','organizer','volunteer']]
        permission=Permission(name='members.manage')
        db.add_all([student,admin,permission,*institutions,*roles]);await db.flush()
        admin_role=roles[1]
        db.add(RolePermission(role_id=admin_role.id,permission_id=permission.id))
        membership=Membership(user_id=admin.id,institution_id=institutions[0].id,status='active')
        db.add(membership);await db.flush()
        db.add(MembershipRole(membership_id=membership.id,role_id=admin_role.id))
        ids=[str(i.id) for i in institutions]
    await post(client,'/auth/login',{'email':'learner@example.org','password':'student-password-123'})
    body={'education_level':'undergraduate','course':'Fictional course','academic_year':'2026–2027'}
    joined=await post(client,f'/institutions/{ids[0]}/join',body)
    assert joined.status_code==201
    mid=joined.json()['id']
    assert (await post(client,f'/institutions/{ids[1]}/join',body)).status_code==201
    assert len((await client.get('/api/v1/users/me/memberships')).json())==2
    assert (await post(client,f'/memberships/{mid}/approve')).status_code==403
    assert (await post(client,f'/memberships/{mid}/roles',{'roles':['organizer']})).status_code==403
    await post(client,'/auth/logout')
    await post(client,'/auth/login',{'email':'reviewer@example.org','password':'reviewer-password-123'})
    assert (await post(client,f'/memberships/{mid}/approve')).status_code==200
    assert (await post(client,f'/memberships/{mid}/roles',{'roles':['student','organizer','volunteer']})).status_code==200
    await post(client,'/auth/logout')
    await post(client,'/auth/login',{'email':'learner@example.org','password':'student-password-123'})
    memberships=(await client.get('/api/v1/users/me/memberships')).json()
    approved=next(m for m in memberships if m['id']==mid)
    assert approved['status']=='active'
    assert set(approved['roles'])=={'student','organizer','volunteer'}
    assert (await client.get(f'/api/v1/institutions/{ids[0]}/members')).status_code==403
