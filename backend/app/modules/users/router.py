import uuid
from starlette.concurrency import run_in_threadpool
from fastapi import Request,APIRouter,Depends,HTTPException
from pydantic import Field
from sqlalchemy import select,update
from app.db.session import session
from app.db.models import User,Membership,MembershipRole,Role,RefreshToken
from app.dependencies.auth import current,is_platform
from app.db.models import Institution
from app.modules.auth.schemas import Input,Change
from app.modules.auth.service import revoke,lock_user
from app.core.security import hasher,verify,now
router=APIRouter(prefix="/users",tags=["Users"])
class Profile(Input):
    first_name: str = Field(min_length=1,max_length=80)
    last_name: str = Field(min_length=1,max_length=80)
    phone: str | None = Field(default=None,max_length=30)
def public(user):
    return {key:getattr(user,key) for key in ("id","first_name","last_name","email","phone","email_verified_at")}
@router.get("/me")
async def me(user=Depends(current),db=Depends(session, scope="function")):
    return {**public(user), "platform_admin":await is_platform(db,user)}
@router.patch("/me")
async def edit(body:Profile,user=Depends(current)):
    for key,value in body.model_dump().items(): setattr(user,key,value)
    return public(user)
@router.post("/me/change-password")
async def change(body:Change,user=Depends(current),db=Depends(session, scope="function")):
    user=await lock_user(db,user.id)
    if not await run_in_threadpool(verify, body.current_password,user.password_hash): raise HTTPException(400,"Invalid current password")
    user.password_hash=await run_in_threadpool(hasher.hash, body.password)
    await revoke(db,user.id)
    return {"message":"Password changed. Sign in again."}
@router.get("/me/memberships")
async def memberships(user=Depends(current),db=Depends(session, scope="function")):
    rows=await db.execute(select(Membership,Institution.name,Role.name)
        .join(Institution,Membership.institution_id==Institution.id)
        .outerjoin(MembershipRole,MembershipRole.membership_id==Membership.id)
        .outerjoin(Role,Role.id==MembershipRole.role_id)
        .where(Membership.user_id==user.id).order_by(Institution.name,Role.name))
    result={}
    for row,name,role in rows:
        info=result.setdefault(row.id,{"institution_name":name,"id":row.id,"institution_id":row.institution_id,"status":row.status,"roles":[]})
        if role: info["roles"].append(role)
    return list(result.values())
@router.get("/me/sessions")
async def sessions(request:Request,user=Depends(current),db=Depends(session, scope="function")):
    rows=(await db.scalars(select(RefreshToken).where(RefreshToken.user_id==user.id,RefreshToken.revoked_at.is_(None),RefreshToken.consumed_at.is_(None),RefreshToken.expires_at>now()))).all()
    sid=request.state.session_id
    return [{"current":r.id==sid,"id":r.id,"created_at":r.created_at,"expires_at":r.expires_at} for r in rows]
@router.delete("/me/sessions/{id}")
async def remove(id:uuid.UUID,user=Depends(current),db=Depends(session, scope="function")):
    row=await db.get(RefreshToken,id)
    if not row or row.user_id!=user.id: raise HTTPException(404,"Session not found")
    await lock_user(db,user.id)
    await db.execute(update(RefreshToken).where(RefreshToken.family_id==row.family_id).values(revoked_at=now()))
    return {"message":"Session revoked"}
@router.post("/me/deactivate")
async def deactivate(user=Depends(current),db=Depends(session, scope="function")):
    user=await lock_user(db,user.id)
    user.status="deactivated"
    await revoke(db,user.id)
    return {"message":"Account deactivated"}
