import secrets
from starlette.concurrency import run_in_threadpool
from fastapi import APIRouter,Depends,HTTPException,Response,Request
from sqlalchemy import select,update
from app.db.session import session
from app.db.models import User,RefreshToken,EmailVerificationToken,PasswordResetToken
from app.core.security import hasher,verify,now,digest
from app.dependencies.auth import current
from .schemas import Register,Login,Email,Token,Reset
from .service import send_token,issue,revoke,lock_user
router=APIRouter(prefix="/auth",tags=["Authentication"])
DUMMY=hasher.hash(secrets.token_urlsafe(32))
@router.post("/register",status_code=202)
async def register(body:Register,db=Depends(session, scope="function")):
    email=str(body.email).strip().lower()
    from sqlalchemy.dialects.postgresql import insert
    hashed=await run_in_threadpool(hasher.hash, body.password)
    inserted=await db.scalar(insert(User).values(email=email,first_name=body.first_name,last_name=body.last_name,password_hash=hashed).on_conflict_do_nothing().returning(User.id))
    if inserted:
        user=await db.get(User,inserted)
        await send_token(db,user,EmailVerificationToken,"verify-email")
    return {"message":"If eligible, you will receive an email with next steps."}
@router.post("/login")
async def login(body:Login,response:Response,db=Depends(session, scope="function")):
    user=await db.scalar(select(User).where(User.email==str(body.email).lower()).with_for_update())
    # Always perform Argon2 work for missing accounts and absent passwords.
    # A dummy match is timing padding only and must never authorize a session.
    stored = user.password_hash if user else None
    valid = await run_in_threadpool(verify, body.password, stored or DUMMY)
    if not stored or not valid or not user or user.status!="active": raise HTTPException(401,"Invalid email or password")
    user.last_login_at=now()
    await issue(db,response,user)
    return {"message":"Signed in"}
@router.post("/refresh")
async def refresh(request:Request,response:Response,db=Depends(session, scope="function")):
    lookup=await db.scalar(select(RefreshToken).where(RefreshToken.token_hash==digest(request.cookies.get("refresh_token",""))))
    if not lookup: raise HTTPException(401,"Session expired")
    user=await lock_user(db,lookup.user_id)
    token=await db.scalar(select(RefreshToken).where(RefreshToken.id==lookup.id).with_for_update().execution_options(populate_existing=True))
    if not token: raise HTTPException(401,"Session expired")
    if token.consumed_at or token.revoked_at:
        await db.execute(update(RefreshToken).where(RefreshToken.family_id==token.family_id).values(revoked_at=now()))
        await db.commit() # Persist reuse detection even when the request is rejected.
        raise HTTPException(401,"Session expired")
    if token.expires_at<=now() or not user or user.status!="active": raise HTTPException(401,"Session expired")
    token.consumed_at=now()
    await issue(db,response,user,token.family_id)
    return {"message":"Session refreshed"}
@router.post("/logout")
async def logout(request:Request,response:Response,db=Depends(session, scope="function")):
    token=await db.scalar(select(RefreshToken).where(RefreshToken.token_hash==digest(request.cookies.get("refresh_token",""))))
    if token:
        await lock_user(db,token.user_id)
        await db.execute(update(RefreshToken).where(RefreshToken.family_id==token.family_id).values(revoked_at=now()))
    for name in ("access_token","refresh_token","csrf_token"): response.delete_cookie(name)
    return {"message":"Signed out"}
@router.post("/verify-email")
async def verify_email(body:Token,db=Depends(session, scope="function")):
    token=await db.scalar(select(EmailVerificationToken).where(EmailVerificationToken.token_hash==digest(body.token)).with_for_update())
    if not token or token.consumed_at or token.expires_at<=now(): raise HTTPException(400,"Invalid or expired link")
    token.consumed_at=now()
    user=await db.get(User,token.user_id)
    user.email_verified_at=now()
    return {"message":"Email verified"}
@router.post("/resend-verification",status_code=202)
async def resend(body:Email,db=Depends(session, scope="function")):
    user=await db.scalar(select(User).where(User.email==str(body.email).lower(),User.status=="active"))
    if user and not user.email_verified_at: await send_token(db,user,EmailVerificationToken,"verify-email")
    return {"message":"If eligible, an email will arrive shortly."}
@router.post("/forgot-password",status_code=202)
async def forgot(body:Email,db=Depends(session, scope="function")):
    user=await db.scalar(select(User).where(User.email==str(body.email).lower(),User.status=="active"))
    if user: await send_token(db,user,PasswordResetToken,"reset-password")
    return {"message":"If eligible, an email will arrive shortly."}
@router.post("/reset-password")
async def reset(body:Reset,db=Depends(session, scope="function")):
    lookup=await db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash==digest(body.token)))
    if not lookup: raise HTTPException(400,"Invalid or expired link")
    user=await lock_user(db,lookup.user_id)
    token=await db.scalar(select(PasswordResetToken).where(PasswordResetToken.id==lookup.id).with_for_update().execution_options(populate_existing=True))
    if not token or token.consumed_at or token.expires_at<=now(): raise HTTPException(400,"Invalid or expired link")
    token.consumed_at=now()
    user=await db.get(User,token.user_id)
    user.password_hash=await run_in_threadpool(hasher.hash, body.password)
    await db.execute(update(PasswordResetToken).where(PasswordResetToken.user_id==user.id).values(consumed_at=now()))
    await revoke(db,user.id)
    return {"message":"Password reset. Sign in again."}
@router.get("/google")
async def google_start():
    import base64,hashlib
    from urllib.parse import urlencode
    import jwt
    from fastapi.responses import RedirectResponse
    from app.core.config import settings
    from app.core.security import opaque
    from datetime import timedelta
    config=settings()
    if not config.google_client_id or not config.google_client_secret:
        raise HTTPException(503,"Google sign-in is not configured")
    state,verifier=opaque(),opaque()
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    response=RedirectResponse("https://accounts.google.com/o/oauth2/v2/auth?"+urlencode({"client_id":config.google_client_id,"redirect_uri":config.google_redirect_uri,"response_type":"code","scope":"openid email profile","state":state,"code_challenge":challenge,"code_challenge_method":"S256"}))
    signed=jwt.encode({"state":state,"verifier":verifier,"exp":now()+timedelta(minutes=10),"purpose":"google"},config.jwt_secret,algorithm="HS256")
    response.set_cookie("oauth_state",signed,httponly=True,secure=config.app_env=="production",samesite="lax",max_age=600,path="/api/v1/auth/google")
    return response

@router.get("/google/callback")
async def google_callback(request:Request,db=Depends(session, scope="function")):
    import jwt,httpx
    from fastapi.responses import RedirectResponse
    from app.core.config import settings
    from app.db.models import AuthIdentity
    config=settings()
    if not config.google_client_id or not config.google_client_secret:
        raise HTTPException(503,"Google sign-in is not configured")
    try:
        saved=jwt.decode(request.cookies.get("oauth_state",""),config.jwt_secret,algorithms=["HS256"],options={"require":["exp","state","verifier","purpose"]})
        if saved["purpose"]!="google" or not secrets.compare_digest(saved["state"],request.query_params.get("state","")):
            raise ValueError()
        code=request.query_params.get("code")
        if not code: raise ValueError()
        async with httpx.AsyncClient(timeout=10) as client:
            exchanged=await client.post("https://oauth2.googleapis.com/token",data={"client_id":config.google_client_id,"client_secret":config.google_client_secret,"redirect_uri":config.google_redirect_uri,"grant_type":"authorization_code","code":code,"code_verifier":saved["verifier"]})
            exchanged.raise_for_status()
            # Identity comes directly from Google's authenticated HTTPS userinfo endpoint.
            info=await client.get("https://openidconnect.googleapis.com/v1/userinfo",headers={"Authorization":"Bearer "+exchanged.json()["access_token"]})
            info.raise_for_status()
            profile=info.json()
        from pydantic import TypeAdapter,EmailStr
        email=str(TypeAdapter(EmailStr).validate_python(profile["email"])).lower()
        if profile.get("email_verified") is not True or not profile.get("sub"): raise ValueError()
    except (jwt.PyJWTError,ValueError,KeyError,httpx.HTTPError):
        raise HTTPException(400,"Google sign-in could not be completed")
    identity=await db.scalar(select(AuthIdentity).where(AuthIdentity.provider=="google",AuthIdentity.subject==profile["sub"]))
    if identity:
        user=await db.get(User,identity.user_id)
        if not user or user.status!="active": raise HTTPException(401,"Sign-in unavailable")
    else:
        # Never link an existing local account using email equality alone.
        if await db.scalar(select(User).where(User.email==email)):
            raise HTTPException(409,"Sign in with your existing account. Provider linking is not available.")
        user=User(email=email,first_name=str(profile.get("given_name","Student"))[:80],last_name=str(profile.get("family_name",""))[:80],email_verified_at=now())
        db.add(user)
        await db.flush()
        db.add(AuthIdentity(user_id=user.id,provider="google",subject=profile["sub"]))
    user.last_login_at=now()
    response=RedirectResponse(config.frontend_url+"/onboarding",status_code=303)
    response.delete_cookie("oauth_state",path="/api/v1/auth/google")
    await issue(db,response,user)
    return response
