import secrets,time,socket
from collections import defaultdict,deque
from fastapi import FastAPI,Request,HTTPException
from fastapi.exceptions import RequestValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError, InterfaceError, TimeoutError as PoolTimeout
from app.core.config import settings
from app.core.exceptions import error
from app.db.session import engine
from app.modules.auth.router import router as auth
from app.modules.users.router import router as users
from app.modules.institutions.router import router as institutions
from app.modules.administration.router import router as administration
from app.modules.events.router import router as events
app=FastAPI(title="Campus Foundation",version="0.1.0")
for router in (auth,users,institutions,administration,events): app.include_router(router,prefix="/api/v1")
attempts=defaultdict(deque)
@app.middleware("http")
async def security(request:Request,call_next):
    if request.method not in ("GET","HEAD","OPTIONS"):
        if request.headers.get("sec-fetch-site") == "cross-site": return error(403,"csrf","Cross-site request denied")
        origin=request.headers.get("origin")
        if origin and origin!=settings().frontend_url: return error(403,"csrf","Invalid origin")
        if request.cookies.get("access_token") or request.cookies.get("refresh_token"):
            cookie=request.cookies.get("csrf_token","")
            if not cookie or not secrets.compare_digest(cookie,request.headers.get("x-csrf-token","")): return error(403,"csrf","Invalid CSRF token")
    if (request.url.path.startswith("/api/v1/auth/") or request.url.path.endswith(("/invitations","/invitations/accept"))) and request.method=="POST" and request.url.path not in ("/api/v1/auth/logout", "/api/v1/auth/refresh"):
        key=(request.client.host,"invitations" if "/invitations" in request.url.path else request.url.path)
        stamp=time.monotonic()
        if key not in attempts and len(attempts)>=10000:
            for old in list(attempts):
                if not attempts[old] or attempts[old][-1]<stamp-900: del attempts[old]
            if len(attempts)>=10000: return error(429,"rate_limit","Try again later")
        queue=attempts[key]
        while queue and queue[0]<stamp-900: queue.popleft()
        if len(queue)>=20: return error(429,"rate_limit","Try again later")
        queue.append(stamp)
        if len(attempts)>10000:
            for old in list(attempts):
                if not attempts[old] or attempts[old][-1]<stamp-900: del attempts[old]
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Cache-Control"]="no-store"
    return response
@app.exception_handler(HTTPException)
async def http_error(request,exc): return error(exc.status_code,"request_error",str(exc.detail))
@app.exception_handler(RequestValidationError)
async def validation_error(request,exc): return error(422,"validation_error","Check the submitted fields")
@app.exception_handler(IntegrityError)
async def conflict(request,exc): return error(409,"conflict","Resource already exists or conflicts with current state")
@app.exception_handler(socket.gaierror)
@app.exception_handler(ConnectionError)
@app.exception_handler(OperationalError)
@app.exception_handler(InterfaceError)
@app.exception_handler(PoolTimeout)
async def unavailable(request,exc):
    return error(503,"unavailable","Service temporarily unavailable")

@app.get("/health",tags=["Health"])
async def health(): return {"status":"ok"}
@app.get("/ready",tags=["Health"])
async def ready():
    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1 FROM alembic_version"))
    return {"status":"ready"}

from app.modules.events import agenda
app.include_router(agenda.router,prefix="/api/v1")
app.include_router(agenda.delegated,prefix="/api/v1")
from app.modules.events import participation
app.include_router(participation.router,prefix="/api/v1")
from app.modules.events import media
app.include_router(media.router,prefix="/api/v1")
from app.modules.artists import router as artists
app.include_router(artists.router,prefix="/api/v1")
from app.modules.artists import program
app.include_router(program.router,prefix="/api/v1")
from app.modules.discovery.router import router as discovery_router
app.include_router(discovery_router,prefix="/api/v1")
