import uuid
from fastapi import APIRouter,Depends,HTTPException,Query
from sqlalchemy import select,delete
from app.db.session import session
from app.db.models import User,Institution,Membership,MembershipRole,Role,StudentProfile,StudentEnrollment,VerificationRequest,AuditLog
from app.dependencies.auth import verified,authorize
from app.modules.auth.service import lock_user
from .schemas import InstitutionInput,Enrollment,Roles
router=APIRouter(tags=["Institutions"])
def serialize(row): return {c.name:getattr(row,c.name) for c in row.__table__.columns}
@router.get("/institutions")
async def listing(q:str=Query(default="",max_length=100),offset:int=Query(default=0,ge=0),limit:int=Query(default=20,ge=1,le=100),db=Depends(session, scope="function")):
    rows=(await db.scalars(select(Institution).where(Institution.verification_status=="approved",Institution.name.ilike("%"+q+"%")).order_by(Institution.name,Institution.id).offset(offset).limit(limit))).all()
    return [serialize(r) for r in rows]
@router.get("/institutions/{id}")
async def detail(id:uuid.UUID,db=Depends(session, scope="function")):
    row=await db.get(Institution,id)
    if not row or row.verification_status!="approved": raise HTTPException(404,"Institution not found")
    return serialize(row)
@router.post("/institutions",status_code=201)
async def create(body:InstitutionInput,user=Depends(verified),db=Depends(session, scope="function")):
    row=Institution(**body.model_dump(mode="json"))
    db.add(row)
    await db.flush()
    db.add(VerificationRequest(institution_id=row.id,requested_by=user.id))
    return serialize(row)
@router.patch("/institutions/{id}")
async def edit(id:uuid.UUID,body:InstitutionInput,user=Depends(verified),db=Depends(session, scope="function")):
    await authorize(db,user,id,"institution.manage")
    row=await db.get(Institution,id)
    if not row: raise HTTPException(404,"Institution not found")
    for k,v in body.model_dump(mode="json").items(): setattr(row,k,v)
    db.add(AuditLog(actor_id=user.id,action="institution.updated",resource_id=id))
    return serialize(row)
@router.post("/institutions/{id}/join",status_code=201)
async def join(id:uuid.UUID,body:Enrollment,user=Depends(verified),db=Depends(session, scope="function")):
    await lock_user(db,user.id)
    row=await db.get(Institution,id)
    if not row or row.verification_status!="approved": raise HTTPException(404,"Institution not found")
    if await db.scalar(select(Membership).where(Membership.user_id==user.id,Membership.institution_id==id)): raise HTTPException(409,"Membership already exists")
    membership=Membership(user_id=user.id,institution_id=id)
    db.add(membership)
    await db.flush()
    role=await db.scalar(select(Role).where(Role.name=="student"))
    db.add(MembershipRole(membership_id=membership.id,role_id=role.id))
    profile=await db.scalar(select(StudentProfile).where(StudentProfile.user_id==user.id))
    if not profile: db.add(StudentProfile(user_id=user.id,education_level=body.education_level))
    db.add(StudentEnrollment(membership_id=membership.id,**body.model_dump(exclude={"education_level"})))
    return serialize(membership)
@router.get("/institutions/{id}/members")
async def members(id:uuid.UUID,offset:int=Query(default=0,ge=0),limit:int=Query(default=20,ge=1,le=100),user=Depends(verified),db=Depends(session, scope="function")):
    await authorize(db,user,id)
    # Contact information and academic records intentionally excluded.
    rows=(await db.execute(select(Membership,User.first_name,User.last_name).join(User).where(Membership.institution_id==id).order_by(Membership.created_at,Membership.id).offset(offset).limit(limit))).all()
    roles={r.id:[] for r,_,_ in rows}
    for key,name in await db.execute(select(MembershipRole.membership_id,Role.name).join(Role).where(MembershipRole.membership_id.in_(list(roles)))):
        roles[key].append(name)
    return [{**serialize(r),"member_name":first+" "+last,"roles":roles[r.id],"editable":r.status=="active" and r.user_id!=user.id} for r,first,last in rows]
async def get_membership(db,user,id):
    row=await db.scalar(select(Membership).where(Membership.id==id).with_for_update())
    if not row: raise HTTPException(404,"Membership not found")
    await authorize(db,user,row.institution_id)
    return row
@router.post("/memberships/{id}/approve")
async def approve(id:uuid.UUID,user=Depends(verified),db=Depends(session, scope="function")):
    row=await get_membership(db,user,id)
    if row.status!="pending": raise HTTPException(409,"Membership is not pending")
    row.status="active"
    db.add(AuditLog(actor_id=user.id,action="membership.approved",resource_id=id))
    return serialize(row)
@router.post("/memberships/{id}/reject")
async def reject(id:uuid.UUID,user=Depends(verified),db=Depends(session, scope="function")):
    row=await get_membership(db,user,id)
    if row.status!="pending": raise HTTPException(409,"Membership is not pending")
    row.status="rejected"
    db.add(AuditLog(actor_id=user.id,action="membership.rejected",resource_id=id))
    return serialize(row)
@router.post("/memberships/{id}/roles")
async def roles(id:uuid.UUID,body:Roles,user=Depends(verified),db=Depends(session, scope="function")):
    row=await get_membership(db,user,id)
    if row.status!="active" or row.user_id==user.id: raise HTTPException(403,"Cannot modify these roles")
    await db.execute(delete(MembershipRole).where(MembershipRole.membership_id==id))
    for name in set(body.roles):
        role=await db.scalar(select(Role).where(Role.name==name))
        db.add(MembershipRole(membership_id=id,role_id=role.id))
    db.add(AuditLog(actor_id=user.id,action="membership.roles_changed",resource_id=id))
    return {"message":"Roles updated"}
