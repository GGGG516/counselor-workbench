from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import STATIC_DIR
from app.database import init_db
from app.routers import (
    archive as archive_router,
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
    talks as talks_router,
)
from app.services.scheduler import start_scheduler, stop_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    archive_router.init_archive_dirs()
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(title="辅导员个人工作台", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard_router.router)
app.include_router(settings_router.router)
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


@app.get("/api/health")
def health_check():
    return {"status": "ok", "version": "1.0.0"}


# 托管前端静态文件（构建后生效）
if STATIC_DIR.exists() and (STATIC_DIR / "index.html").exists():
    assets_dir = STATIC_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        target = STATIC_DIR / full_path
        if full_path and target.exists() and target.is_file():
            return FileResponse(str(target))
        return FileResponse(str(STATIC_DIR / "index.html"))
