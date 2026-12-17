import uuid
from fastapi import APIRouter,Depends,HTTPException,Query
from sqlalchemy import select
from app.db.session import session
from app.db.models import VerificationRequest,Institution,Membership,MembershipRole,Role,AuditLog
from app.dependencies.auth import platform
from app.modules.institutions.router import serialize
router=APIRouter(prefix="/admin",tags=["Administration"])
@router.get("/verification-requests")
async def listing(offset:int=Query(default=0,ge=0),limit:int=Query(default=20,ge=1,le=100),user=Depends(platform),db=Depends(session, scope="function")):
    return [{**serialize(r),"institution_name":name} for r,name in await db.execute(select(VerificationRequest,Institution.name).join(Institution).order_by(VerificationRequest.created_at).offset(offset).limit(limit))]
async def decide(db,user,id,status):
    row=await db.scalar(select(VerificationRequest).where(VerificationRequest.id==id).with_for_update())
    if not row: raise HTTPException(404,"Request not found")
    if row.status!="pending": raise HTTPException(409,"Already reviewed")
    row.status=status
    institution=await db.get(Institution,row.institution_id)
    institution.verification_status=status
    if status=="approved":
        membership=Membership(user_id=row.requested_by,institution_id=row.institution_id,status="active")
        db.add(membership)
        await db.flush()
        role=await db.scalar(select(Role).where(Role.name=="institution_admin"))
        db.add(MembershipRole(membership_id=membership.id,role_id=role.id))
    db.add(AuditLog(actor_id=user.id,action="institution."+status,resource_id=row.institution_id))
    # SQL onupdate expires updated_at during autoflush. Load it explicitly
    # before the synchronous serializer reads every column.
    await db.flush()
    await db.refresh(row, attribute_names=["updated_at"])
    return serialize(row)
@router.post("/verification-requests/{id}/approve")
async def approve(id:uuid.UUID,user=Depends(platform),db=Depends(session, scope="function")): return await decide(db,user,id,"approved")
@router.post("/verification-requests/{id}/reject")
async def reject(id:uuid.UUID,user=Depends(platform),db=Depends(session, scope="function")): return await decide(db,user,id,"rejected")
