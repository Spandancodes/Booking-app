from sqlalchemy import select
from app.db.session import Session
from app.db.models import (User,Institution,Membership,Role,Permission,RolePermission,
    MembershipRole,PlatformUserRole,VerificationRequest,AuditLog)
from app.core.security import hasher,now
from tests_support import post

async def build_tenants():
    async with Session.begin() as db:
        roles={name:await db.scalar(select(Role).where(Role.name==name)) for name in ['student','organizer','faculty','institution_admin','platform_admin','volunteer']}
        permissions=(await db.scalars(select(Permission))).all()
        db.add_all([*roles.values(),*permissions]);await db.flush()
        for permission in permissions:
            if not await db.get(RolePermission,(roles['institution_admin'].id,permission.id)):
                db.add(RolePermission(role_id=roles['institution_admin'].id,permission_id=permission.id))
        schools=[Institution(name='School '+str(i),slug='school-'+str(i),institution_type='school',verification_status='approved') for i in range(2)]
        users={name:User(first_name='Fictional',last_name=name,email=name+'@example.org',password_hash=hasher.hash('tenancy-password-123'),email_verified_at=now()) for name in ['admin','student','platform','organizer','other_admin','other_student']}
        db.add_all([*schools,*users.values()]);await db.flush()
        db.add(PlatformUserRole(user_id=users['platform'].id,role_id=roles['platform_admin'].id))
        admin=Membership(user_id=users['admin'].id,institution_id=schools[0].id,status='active')
        student=Membership(user_id=users['student'].id,institution_id=schools[0].id,status='pending')
        cross=Membership(user_id=users['student'].id,institution_id=schools[1].id,status='pending')
        db.add_all([admin,student,cross]);await db.flush()
        db.add_all([MembershipRole(membership_id=admin.id,role_id=roles['institution_admin'].id),MembershipRole(membership_id=student.id,role_id=roles['student'].id)])
        for who,institution,role_name in [('organizer',0,'organizer'),('other_admin',1,'institution_admin'),('other_student',1,'student')]:
            row=Membership(user_id=users[who].id,institution_id=schools[institution].id,status='active')
            db.add(row);await db.flush()
            db.add(MembershipRole(membership_id=row.id,role_id=roles[role_name].id))
        return {'schools':[s.id for s in schools],'admin':admin.id,'student':student.id,'cross':cross.id}

