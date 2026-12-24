import io
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.config import ARCHIVE_DIR, BACKUP_DIR, DB_PATH
from app.database import init_db

router = APIRouter(prefix="/api/backup", tags=["backup"])


class BackupOptions(BaseModel):
    include_archive: bool = False


@router.get("/list")
def list_backups():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    files = []
    for p in sorted(BACKUP_DIR.glob("*.zip"), key=lambda x: x.stat().st_mtime, reverse=True):
        st = p.stat()
        files.append(
            {
                "name": p.name,
                "size": st.st_size,
                "created_at": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
    return {"items": files, "backup_dir": str(BACKUP_DIR)}


def _write_atomic_db_to_zip(zf: zipfile.ZipFile):
    """通过 SQLite 在线备份 API 导出一致性快照，避免并发写入导致备份损坏。"""
    if not DB_PATH.exists():
        return
    tmp_fd, tmp_name = tempfile.mkstemp(suffix=".db")
    tmp_path = Path(tmp_name)
    try:
        import os
        os.close(tmp_fd)
        src = sqlite3.connect(str(DB_PATH))
        dst = sqlite3.connect(str(tmp_path))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        zf.write(tmp_path, arcname="data/workbench.db")
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


@router.post("/create")
def create_backup(payload: BackupOptions):
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = "全量备份" if payload.include_archive else "数据库备份"
    zip_name = f"工作台{suffix}_{ts}.zip"
    zip_path = BACKUP_DIR / zip_name

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        _write_atomic_db_to_zip(zf)
        if payload.include_archive and ARCHIVE_DIR.exists():
            for p in ARCHIVE_DIR.rglob("*"):
                if p.is_file():
                    rel = p.relative_to(ARCHIVE_DIR)
                    zf.write(p, arcname=f"归档资料/{rel.as_posix()}")

    return {"ok": True, "name": zip_name, "size": zip_path.stat().st_size}


@router.get("/download")
def download_backup(name: str = Query(...)):
    safe_name = Path(name).name
    target = BACKUP_DIR / safe_name
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="备份文件不存在")
    return FileResponse(str(target), filename=safe_name)


@router.delete("/item")
def delete_backup(name: str = Query(...)):
    safe_name = Path(name).name
    target = BACKUP_DIR / safe_name
    if not target.exists():
        raise HTTPException(status_code=404, detail="备份文件不存在")
    target.unlink()
    return {"ok": True}


@router.post("/restore")
async def restore_backup(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="请上传由工作台导出的 .zip 备份包")

    content = await file.read()
    try:
        zf = zipfile.ZipFile(io.BytesIO(content))
    except zipfile.BadZipFile:
        raise HTTPException(status_code=400, detail="备份压缩包已损坏")

    names = zf.namelist()
    if "data/workbench.db" not in names:
        raise HTTPException(status_code=400, detail="备份包中未找到 data/workbench.db")

    db_bytes = zf.read("data/workbench.db")
    if not db_bytes.startswith(b"SQLite format 3\x00"):
        raise HTTPException(status_code=400, detail="备份包中的数据库文件格式无效")

    # 恢复前先自动保存一份当前数据库的安全快照
    if DB_PATH.exists():
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        snap = BACKUP_DIR / f"恢复前自动快照_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
        with zipfile.ZipFile(snap, "w", compression=zipfile.ZIP_DEFLATED) as szf:
            _write_atomic_db_to_zip(szf)

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(DB_PATH, "wb") as dst:
        dst.write(db_bytes)
    init_db()

    restored_files = 0
    for member in names:
        if member.startswith("归档资料/") and not member.endswith("/"):
            rel = member[len("归档资料/"):]
            dest = (ARCHIVE_DIR / rel).resolve()
            if ARCHIVE_DIR.resolve() in dest.parents:
                dest.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member) as src, open(dest, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                restored_files += 1

    return {"ok": True, "restored_archive_files": restored_files}
