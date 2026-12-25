from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response

from app.config import STATIC_DIR
from app.database import init_db
from app.routers import (
    archive as archive_router,
    assistant as assistant_router,
    auth as auth_router,
    backup as backup_router,
    daily_news as daily_news_router,
    dashboard as dashboard_router,
    employment as employment_router,
    links as links_router,
    media as media_router,
    quiz as quiz_router,
    reminders as reminders_router,
    settings as settings_router,
    students as students_router,
    sync as sync_router,
    talks as talks_router,
    updates as updates_router,
)
from app.services import auth as auth_svc
from app.services.scheduler import start_scheduler, stop_scheduler
from app.version import APK_VERSION, APP_VERSION, BUILD_DATE

AUTH_WHITELIST = {
    "/api/health",
    "/api/auth/status",
    "/api/auth/unlock",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    archive_router.init_archive_dirs()
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(title="辅导员个人工作台", version=APP_VERSION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8765",
        "http://localhost:8765",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def privacy_lock_middleware(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/") and path not in AUTH_WHITELIST:
        if auth_svc.is_lock_enabled():
            token = request.cookies.get(auth_svc.COOKIE_NAME, "")
            if not auth_svc.is_session_valid(token):
                return JSONResponse(
                    status_code=401,
                    content={"detail": "工作台已锁定，请先输入隐私密码解锁", "locked": True},
                )
    return await call_next(request)


app.include_router(auth_router.router)
app.include_router(dashboard_router.router)
app.include_router(settings_router.router)
app.include_router(sync_router.router)
app.include_router(archive_router.router)
app.include_router(students_router.router)
app.include_router(talks_router.router)
app.include_router(employment_router.router)
app.include_router(reminders_router.router)
app.include_router(links_router.router)
app.include_router(daily_news_router.router)
app.include_router(quiz_router.router)
app.include_router(media_router.router)
app.include_router(backup_router.router)
app.include_router(updates_router.router)
app.include_router(assistant_router.router)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "version": APP_VERSION,
        "apk_version": APK_VERSION,
        "build_date": BUILD_DATE,
    }


# 托管前端静态文件（构建后生效）
if STATIC_DIR.exists() and (STATIC_DIR / "index.html").exists():
    assets_dir = STATIC_DIR / "assets"

    @app.get("/assets/{file_path:path}")
    def serve_assets(file_path: str):
        target = (assets_dir / file_path).resolve()
        if assets_dir.resolve() in target.parents and target.exists() and target.is_file():
            return FileResponse(str(target))
        if file_path.endswith(".js"):
            return Response(
                content="window.location.replace(window.location.pathname + '?_v=' + Date.now());export default {};",
                media_type="application/javascript",
                headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
            )
        return Response(status_code=404)

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        static_root = STATIC_DIR.resolve()
        if full_path:
            target = (static_root / full_path).resolve()
            if static_root in target.parents and target.exists() and target.is_file():
                return FileResponse(str(target))
        return FileResponse(
            str(STATIC_DIR / "index.html"),
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "Pragma": "no-cache",
                "Expires": "0",
            },
        )
