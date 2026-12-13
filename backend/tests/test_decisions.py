"""Decision tables prove both allow and deny paths through actual RBAC joins."""
import asyncio
import pytest
from sqlalchemy import select,func
from app.db.session import Session
from app.db.models import Membership,MembershipRole,AuditLog,Role,User
from tests_support import post

@pytest.mark.parametrize('actor,expected',[
    ('admin',200),('platform',200),('student',403),('organizer',403),('other_admin',403),('other_student',403)
])
async def test_permission_decision_table(client,tenants,actor,expected):
    # Arrange: two institutions, independent actors, real catalog permissions.
    await post(client,'/auth/login',{'email':actor+'@example.org','password':'tenancy-password-123'})
    async with Session() as db:
        before=(await db.get(Membership,tenants['student'])).status
        roles=await db.scalar(select(func.count()).select_from(MembershipRole))
        audits=await db.scalar(select(func.count()).select_from(AuditLog))
    # Act: guessed target IDs must never bypass institution-scoped authorization.
    result=await post(client,f"/memberships/{tenants['student']}/approve")
    assert result.status_code==expected
    # Assert: positive controls prevent a suite that 'passes' by denying everyone.
    async with Session() as db:
        state=(await db.get(Membership,tenants['student'])).status
        assert state==('active' if expected==200 else before)
        assert await db.scalar(select(func.count()).select_from(MembershipRole))==roles
        assert await db.scalar(select(func.count()).select_from(AuditLog))==audits+(1 if expected==200 else 0)
    if expected==403:
        assert 'student@example.org' not in result.text and 'tenancy-password-123' not in result.text

@pytest.mark.parametrize('status',['pending','rejected','revoked'])
async def test_inactive_membership_cannot_supply_permissions(client,tenants,status):
    async with Session.begin() as db:
        row=await db.get(Membership,tenants['admin']);row.status=status
    await post(client,'/auth/login',{'email':'admin@example.org','password':'tenancy-password-123'})
    assert (await client.get(f"/api/v1/institutions/{tenants['schools'][0]}/members")).status_code==403

async def test_multiple_tenant_roles_do_not_leak_authority(client,tenants):
    async with Session.begin() as db:
        user=await db.scalar(select(User).where(User.email=='admin@example.org'))
        role=await db.scalar(select(Role).where(Role.name=='student'))
        row=Membership(user_id=user.id,institution_id=tenants['schools'][1],status='active')
        db.add(row);await db.flush()
        db.add(MembershipRole(membership_id=row.id,role_id=role.id))
    await post(client,'/auth/login',{'email':'admin@example.org','password':'tenancy-password-123'})
    assert (await client.get(f"/api/v1/institutions/{tenants['schools'][0]}/members")).status_code==200
    assert (await client.get(f"/api/v1/institutions/{tenants['schools'][1]}/members")).status_code==403
    assert (await client.get('/api/v1/institutions')).status_code==200

async def test_concurrent_membership_decisions_are_atomic(client,tenants,monkeypatch):
    from httpx import AsyncClient,ASGITransport
    from app.main import app
    from app.modules.institutions import router as module
    await post(client,'/auth/login',{'email':'admin@example.org','password':'tenancy-password-123'})
    # Both requests reach the real row-lock acquisition; no status/DB result is mocked.
    gate=asyncio.Barrier(2)
    original=module.get_membership
    async def synchronized(*args):
        await asyncio.wait_for(gate.wait(),10)
        return await original(*args)
    monkeypatch.setattr(module,'get_membership',synchronized)
    async def decide(verb):
        async with AsyncClient(transport=ASGITransport(app=app),base_url='http://test',cookies=dict(client.cookies)) as c:
            return verb,await post(c,f"/memberships/{tenants['student']}/{verb}")
    results=await asyncio.gather(decide('approve'),decide('reject'))
    assert sorted(response.status_code for _,response in results)==[200,409]
    winner=next(verb for verb,response in results if response.status_code==200)
    async with Session() as db:
        row=await db.get(Membership,tenants['student'])
        assert row.status==('active' if winner=='approve' else 'rejected')
        logs=(await db.scalars(select(AuditLog).where(AuditLog.resource_id==row.id))).all()
        assert len(logs)==1 and logs[0].action==('membership.approved' if winner=='approve' else 'membership.rejected')

async def test_duplicate_membership_and_audit_invariants(client,tenants):
    await post(client,'/auth/login',{'email':'student@example.org','password':'tenancy-password-123'})
    result=await post(client,f"/institutions/{tenants['schools'][0]}/join",{'education_level':'school'})
    assert result.status_code==409
    async with Session() as db:
        assert await db.scalar(select(func.count()).select_from(Membership))==6
        assert await db.scalar(select(func.count()).select_from(AuditLog))==0

@pytest.mark.parametrize('status',['active','rejected','revoked'])
@pytest.mark.parametrize('verb',['approve','reject'])
async def test_invalid_membership_state_transitions(client,tenants,status,verb):
    # Decision-table testing: every terminal/non-pending state rejects both decisions.
    async with Session.begin() as db:
        row=await db.get(Membership,tenants['student']);row.status=status
    await post(client,'/auth/login',{'email':'admin@example.org','password':'tenancy-password-123'})
    assert (await post(client,f"/memberships/{tenants['student']}/{verb}")).status_code==409
    async with Session() as db:
        assert (await db.get(Membership,tenants['student'])).status==status
        assert await db.scalar(select(func.count()).select_from(AuditLog))==0

async def test_cross_institution_role_assignment_has_no_side_effects(client,tenants):
    async with Session.begin() as db:
        row=await db.get(Membership,tenants['cross']);row.status='active'
        before=(await db.execute(select(MembershipRole.membership_id,MembershipRole.role_id))).all()
    await post(client,'/auth/login',{'email':'admin@example.org','password':'tenancy-password-123'})
    response=await post(client,f"/memberships/{tenants['cross']}/roles",{'roles':['institution_admin']})
    assert response.status_code==403
    async with Session() as db:
        after=(await db.execute(select(MembershipRole.membership_id,MembershipRole.role_id))).all()
        assert set(after)==set(before)
        assert await db.scalar(select(func.count()).select_from(AuditLog))==0
