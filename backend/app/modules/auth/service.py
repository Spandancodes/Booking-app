import uuid
from datetime import timedelta
from email.message import EmailMessage
from sqlalchemy import update, select
from fastapi import HTTPException
from app.core.config import settings
from app.core.security import opaque,digest,now,access
from app.db.models import RefreshToken, User
async def send_token(db,user,model,path):
    import aiosmtplib
    raw=opaque()
    db.add(model(user_id=user.id, token_hash=digest(raw),expires_at=now()+timedelta(hours=1)))
    msg=EmailMessage()
    msg["From"]=settings().email_from
    msg["To"]=user.email
    msg["Subject"]="Campus account action"
    msg.set_content(f"Open {settings().frontend_url}/{path}#token={raw} to continue. This link expires in one hour.")
    try:
        await aiosmtplib.send(msg,hostname=settings().smtp_host,port=settings().smtp_port,username=settings().smtp_username or None,password=settings().smtp_password or None,start_tls=settings().app_env=="production",timeout=10)
    except (aiosmtplib.SMTPException, OSError):
        # Preserve rollback and avoid logging an SMTP exception with sensitive context.
        raise HTTPException(503,"Email delivery is temporarily unavailable") from None
async def issue(db,response,user,family=None):
    raw=opaque()
    token=RefreshToken(user_id=user.id, token_hash=digest(raw),family_id=family or uuid.uuid4(),expires_at=now()+timedelta(days=settings().jwt_refresh_token_expire_days))
    db.add(token)
    await db.flush()
    secure=settings().app_env=="production"
    access_seconds = settings().jwt_access_token_expire_minutes * 60
    refresh_seconds = settings().jwt_refresh_token_expire_days * 86400
    response.set_cookie("access_token",access(user.id,token.id),httponly=True,secure=secure,samesite="lax",max_age=access_seconds,expires=access_seconds)
    response.set_cookie("refresh_token",raw,httponly=True,secure=secure,samesite="lax",max_age=refresh_seconds,expires=refresh_seconds)
    response.set_cookie("csrf_token",opaque(),httponly=False,secure=secure,samesite="lax",max_age=refresh_seconds,expires=refresh_seconds)
async def revoke(db,user_id):
    await lock_user(db,user_id)
    await db.execute(update(RefreshToken).where(RefreshToken.user_id==user_id).values(revoked_at=now()))

async def lock_user(db, user_id):
    return await db.scalar(select(User).where(User.id==user_id).with_for_update().execution_options(populate_existing=True))
