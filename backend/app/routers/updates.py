from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from pydantic import BaseModel

from app.services import updater as upd

router = APIRouter(prefix="/api/updates", tags=["updates"])


class ApplyOnlinePayload(BaseModel):
    package_url: str = ""
    package_sha256: str = ""
    mirror_prefix: str = ""
    custom_manifest_url: str = ""


@router.get("/info")
def get_update_info():
    return upd.get_local_update_info()


@router.get("/check")
def check_updates(custom_url: str = Query(default="")):
    return upd.check_online_update(custom_url=custom_url)


@router.post("/apply-online")
def apply_online_update(payload: ApplyOnlinePayload):
    pkg_url = payload.package_url.strip()
    pkg_sha = payload.package_sha256.strip()
    prefix = payload.mirror_prefix.strip()

    if not pkg_url:
        chk = upd.check_online_update(custom_url=payload.custom_manifest_url)
        if not chk.get("ok"):
            raise HTTPException(status_code=503, detail=chk.get("detail") or "无法连接在线更新源")
        if not chk.get("has_update"):
            return {"ok": True, "already_latest": True, "version": chk.get("current_version")}
        pkg_url = chk.get("package_url", "")
        pkg_sha = chk.get("package_sha256", "")
        prefix = chk.get("mirror_prefix", "")

    try:
        raw = upd.download_online_package(pkg_url, expected_sha256=pkg_sha, preferred_prefix=prefix)
        staged = upd.validate_and_stage_package(raw)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    snap = upd.create_pre_update_snapshot(staged["version"])
    upd.apply_staged_update_and_restart(staged["version"])
    return {
        "ok": True,
        "restarting": True,
        "target_version": staged["version"],
        "apk_version": staged["apk_version"],
        "file_count": staged["file_count"],
        "snapshot": snap,
    }


@router.post("/apply-file")
async def apply_offline_update_file(file: UploadFile = File(...)):
    name = (file.filename or "").lower()
    if not name.endswith((".wbupd", ".zip")):
        raise HTTPException(status_code=400, detail="请上传 .wbupd 升级包文件")

    raw = await file.read()
    try:
        staged = upd.validate_and_stage_package(raw)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    snap = upd.create_pre_update_snapshot(staged["version"])
    upd.apply_staged_update_and_restart(staged["version"])
    return {
        "ok": True,
        "restarting": True,
        "target_version": staged["version"],
        "apk_version": staged["apk_version"],
        "file_count": staged["file_count"],
        "snapshot": snap,
    }
