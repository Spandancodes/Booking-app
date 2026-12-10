import pytest
from sqlalchemy import select
from app.db.session import Session
from app.db.models import (User,Institution,Membership,Role,Permission,RolePermission,
    MembershipRole,PlatformUserRole,VerificationRequest,AuditLog)
from app.core.security import hasher,now
from tests_support import post

@pytest.fixture
async def tenants(client):
    async with Session.begin() as db:
        roles={name:Role(name=name) for name in ['student','organizer','faculty','institution_admin','platform_admin','volunteer']}
        permissions=[Permission(name='members.manage'),Permission(name='institution.manage')]
        db.add_all([*roles.values(),*permissions]);await db.flush()
        for permission in permissions:
            db.add(RolePermission(role_id=roles['institution_admin'].id,permission_id=permission.id))
        schools=[Institution(name='School '+str(i),slug='school-'+str(i),institution_type='school',verification_status='approved') for i in range(2)]
        users={name:User(first_name='Fictional',last_name=name,email=name+'@example.org',password_hash=hasher.hash('tenancy-password-123'),email_verified_at=now()) for name in ['admin','student','platform']}
        db.add_all([*schools,*users.values()]);await db.flush()
        db.add(PlatformUserRole(user_id=users['platform'].id,role_id=roles['platform_admin'].id))
        admin=Membership(user_id=users['admin'].id,institution_id=schools[0].id,status='active')
        student=Membership(user_id=users['student'].id,institution_id=schools[0].id,status='pending')
        cross=Membership(user_id=users['student'].id,institution_id=schools[1].id,status='pending')
        db.add_all([admin,student,cross]);await db.flush()
        db.add_all([MembershipRole(membership_id=admin.id,role_id=roles['institution_admin'].id),MembershipRole(membership_id=student.id,role_id=roles['student'].id)])
        return {'schools':[s.id for s in schools],'admin':admin.id,'student':student.id,'cross':cross.id}

async def login(client,who):
    assert (await post(client,'/auth/login',{'email':who+'@example.org','password':'tenancy-password-123'})).status_code==200

async def test_cross_institution_mutations_and_membership_rejection(client,tenants):
    await login(client,'admin')
    own,other=tenants['schools']
    assert (await client.get(f'/api/v1/institutions/{other}/members')).status_code==403
    payload={'name':'Changed','slug':'changed','institution_type':'school'}
    assert (await client.patch(f'/api/v1/institutions/{other}',json=payload,headers={'X-CSRF-Token':client.cookies['csrf_token']})).status_code==403
    assert (await post(client,f"/memberships/{tenants['cross']}/approve")).status_code==403
    assert (await post(client,f"/memberships/{tenants['cross']}/reject")).status_code==403
    assert (await post(client,f"/memberships/{tenants['student']}/reject")).status_code==200
    assert (await post(client,f"/memberships/{tenants['student']}/approve")).status_code==409
    async with Session() as db:
        assert (await db.get(Membership,tenants['cross'])).status=='pending'
        assert (await db.get(Membership,tenants['student'])).status=='rejected'
        assert len((await db.scalars(select(AuditLog))).all())==1

async def test_revoked_admin_membership_loses_permission_immediately(client,tenants):
    await login(client,'admin')
    endpoint=f"/api/v1/institutions/{tenants['schools'][0]}/members"
    assert (await client.get(endpoint)).status_code==200
    async with Session.begin() as db:
        row=await db.get(Membership,tenants['admin']);row.status='revoked'
    assert (await client.get(endpoint)).status_code==403
    assert (await post(client,f"/memberships/{tenants['student']}/approve")).status_code==403

async def test_institution_verification_and_privileged_role_scope(client,tenants):
    await login(client,'student')
    body={'name':'Fictional New School','slug':'fictional-new','institution_type':'school'}
    created=await post(client,'/institutions',body)
    assert created.status_code==201
    id=created.json()['id']
    assert (await client.get('/api/v1/institutions/'+id)).status_code==404
    assert (await client.get('/api/v1/admin/verification-requests')).status_code==403
    async with Session() as db:
        request=await db.scalar(select(VerificationRequest))
        request_id=request.id
    assert (await post(client,f'/admin/verification-requests/{request_id}/approve')).status_code==403
    await post(client,'/auth/logout')
    await login(client,'platform')
    assert (await post(client,f'/admin/verification-requests/{request_id}/approve')).status_code==200
    assert (await post(client,f'/admin/verification-requests/{request_id}/approve')).status_code==409
    assert (await client.get('/api/v1/institutions/'+id)).status_code==200
    await post(client,'/auth/logout');await login(client,'student')
    memberships=(await client.get('/api/v1/users/me/memberships')).json()
    granted=next(m for m in memberships if m['institution_id']==id)
    assert granted['roles']==['institution_admin'] and granted['status']=='active'
    assert (await client.get(f"/api/v1/institutions/{tenants['schools'][0]}/members")).status_code==403

async def test_institution_verification_rejection(client,tenants):
    await login(client,'student')
    created=await post(client,'/institutions',{'name':'Rejected School','slug':'rejected','institution_type':'school'})
    id=created.json()['id']
    async with Session() as db:
        request=await db.scalar(select(VerificationRequest));request_id=request.id
    await post(client,'/auth/logout');await login(client,'platform')
    assert (await post(client,f'/admin/verification-requests/{request_id}/reject')).status_code==200
    async with Session() as db:
        assert (await db.get(Institution,id)).verification_status=='rejected'
        assert not await db.scalar(select(Membership).where(Membership.institution_id==id))
