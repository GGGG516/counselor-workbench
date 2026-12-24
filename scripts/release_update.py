r"""
开发者一键生成「迷你升级包 (.wbupd)」与「update-manifest.json」工具。
- 体积仅约 1.5 MB（只包含程序与内置安卓安装包，绝不包含 data/、归档资料/、备份/、runtime/、.venv/、*.jks）
- 逐文件生成 SHA-256 校验清单
- 支持两种分发：
  1) 直接把 releases/韩老师工作台_升级包_vX.Y.Z.wbupd 发到微信，韩老师拖进工作台设置页一键升级
  2) 附带 --publish 参数自动发布到 GitHub Releases，韩老师点「检查在线更新」即可一键升级

用法示例：
  backend\.venv\Scripts\python.exe scripts\release_update.py --notes "新增学生批量删除与离线 Excel 导入"
  backend\.venv\Scripts\python.exe scripts\release_update.py --version 1.5.1 --notes "修复某问题" --publish
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = BASE_DIR / "backend"
VERSION_FILE = BACKEND_DIR / "app" / "version.py"
RELEASES_DIR = BASE_DIR / "releases"
GH_CMD = Path(r"C:\Users\15568\.gemini\config\plugins\github\skills\github\scripts\gh.cmd")

sys.path.insert(0, str(BACKEND_DIR))
from app.services.updater import is_allowed_update_path


def read_version_meta():
    text = VERSION_FILE.read_text(encoding="utf-8")
    def pick(name, default=""):
        m = re.search(rf'^{name}\s*=\s*"([^"]*)"', text, flags=re.M)
        return m.group(1) if m else default
    def pick_int(name, default=1):
        m = re.search(rf'^{name}\s*=\s*(\d+)', text, flags=re.M)
        return int(m.group(1)) if m else default
    return {
        "version": pick("APP_VERSION", "1.5.1"),
        "apk_version": pick("APK_VERSION", "1.2.0"),
        "apk_version_code": pick_int("APK_VERSION_CODE", 5),
        "github_repo": pick("GITHUB_REPO", "GGGG516/counselor-workbench"),
    }


def bump_version_file(new_version: str):
    text = VERSION_FILE.read_text(encoding="utf-8")
    today = datetime.now().strftime("%Y-%m-%d")
    text = re.sub(r'^APP_VERSION\s*=\s*"[^"]*"', f'APP_VERSION = "{new_version}"', text, flags=re.M)
    text = re.sub(r'^BUILD_DATE\s*=\s*"[^"]*"', f'BUILD_DATE = "{today}"', text, flags=re.M)
    VERSION_FILE.write_text(text, encoding="utf-8")


def collect_release_files():
    collected = []
    # 1. backend/app/** 与 backend/static/**
    for sub in (BACKEND_DIR / "app", BACKEND_DIR / "static"):
        if not sub.exists():
            continue
        for p in sorted(sub.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(BASE_DIR).as_posix()
            if "/__pycache__/" in f"/{rel}/" or p.suffix in (".pyc", ".pyo"):
                continue
            if is_allowed_update_path(rel):
                collected.append((rel, p))

    # 2. 单文件白名单
    for rel in (
        "backend/launcher.py",
        "backend/app_icon.ico",
        "韩老师工作台_安卓版.apk",
        "学生信息导入模板.xlsx",
    ):
        p = BASE_DIR / rel
        if p.exists() and p.is_file() and is_allowed_update_path(rel):
            collected.append((rel, p))

    return collected


def build_wbupd(version: str, apk_version: str, apk_version_code: int, github_repo: str, notes: str):
    RELEASES_DIR.mkdir(parents=True, exist_ok=True)
    files = collect_release_files()
    assert files, "No files collected for update package"

    pkg_name = f"han-workbench-update-v{version}.wbupd"
    pkg_path = RELEASES_DIR / pkg_name
    file_hashes = {}

    with zipfile.ZipFile(pkg_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for rel, src in files:
            blob = src.read_bytes()
            file_hashes[rel] = hashlib.sha256(blob).hexdigest()
            zf.writestr(f"files/{rel}", blob)

        manifest = {
            "magic": "WB_UPDATE_V1",
            "version": version,
            "apk_version": apk_version,
            "apk_version_code": apk_version_code,
            "built_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "release_notes": notes,
            "files": file_hashes,
        }
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))

    pkg_bytes = pkg_path.read_bytes()
    pkg_sha256 = hashlib.sha256(pkg_bytes).hexdigest()
    pkg_size = len(pkg_bytes)

    # 同步复制最新 APK 到 releases/（纯 ASCII 文件名防止 GitHub Releases 改写中文附件名导致 404）
    apk_src = BASE_DIR / "韩老师工作台_安卓版.apk"
    apk_asset_name = f"han-workbench-android-v{apk_version}.apk"
    apk_out = RELEASES_DIR / apk_asset_name
    apk_size = 0
    apk_sha256 = ""
    if apk_src.exists():
        apk_bytes = apk_src.read_bytes()
        apk_out.write_bytes(apk_bytes)
        apk_size = len(apk_bytes)
        apk_sha256 = hashlib.sha256(apk_bytes).hexdigest()

    online_manifest = {
        "magic": "WB_UPDATE_MANIFEST_V1",
        "version": version,
        "apk_version": apk_version,
        "apk_version_code": apk_version_code,
        "published_at": datetime.now().strftime("%Y-%m-%d"),
        "release_notes": notes,
        "package_name": pkg_name,
        "package_url": f"https://github.com/{github_repo}/releases/download/v{version}/{pkg_name}",
        "package_size": pkg_size,
        "package_sha256": pkg_sha256,
        "apk_name": apk_asset_name,
        "apk_url": f"https://github.com/{github_repo}/releases/download/v{version}/{apk_asset_name}",
        "apk_size": apk_size,
        "apk_sha256": apk_sha256,
    }
    manifest_path = RELEASES_DIR / "update-manifest.json"
    manifest_path.write_text(json.dumps(online_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    return pkg_path, manifest_path, apk_out if apk_out.exists() else None, pkg_size, pkg_sha256, len(files)


def publish_to_github(github_repo: str, version: str, notes: str, pkg_path: Path, manifest_path: Path, apk_path):
    gh = str(GH_CMD) if GH_CMD.exists() else "gh"
    tag = f"v{version}"
    assets = [str(pkg_path), str(manifest_path)]
    if apk_path and apk_path.exists():
        assets.append(str(apk_path))
    cmd = [
        gh, "release", "create", tag,
        *assets,
        "-R", github_repo,
        "--title", f"韩老师的辅导员工作台 {tag}",
        "--notes", notes or f"版本 {tag} 更新",
    ]
    print(">>", " ".join(cmd))
    subprocess.run(cmd, check=True)


def main():
    parser = argparse.ArgumentParser(description="生成韩老师工作台 .wbupd 迷你升级包与手机 APK 发版清单")
    parser.add_argument("--version", default="", help="可选：将 version.py 更新为指定版本号（如 1.5.2）")
    parser.add_argument("--notes", default="功能优化与问题修复", help="本次更新说明")
    parser.add_argument("--publish", action="store_true", help="同时发布到 GitHub Releases 供电脑与手机一键在线更新")
    args = parser.parse_args()

    if args.version.strip():
        bump_version_file(args.version.strip().lstrip("vV"))

    meta = read_version_meta()
    pkg_path, manifest_path, apk_out, size_b, sha, count = build_wbupd(
        meta["version"], meta["apk_version"], meta["apk_version_code"], meta["github_repo"], args.notes
    )
    print(f"WBUPD_READY: {pkg_path} ({size_b / 1024 / 1024:.2f} MB, {count} files)")
    print(f"SHA256: {sha}")
    if apk_out:
        print(f"APK_ASSET: {apk_out} ({apk_out.stat().st_size / 1024:.1f} KB)")
    print(f"MANIFEST: {manifest_path}")

    if args.publish:
        publish_to_github(meta["github_repo"], meta["version"], args.notes, pkg_path, manifest_path, apk_out)
        print(f"PUBLISHED_RELEASE: https://github.com/{meta['github_repo']}/releases/tag/v{meta['version']}")


if __name__ == "__main__":
    main()
