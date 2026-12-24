"""
将最新后端代码、构建后的前端静态产物、手机离线单页版与安卓 APK
同步更新至根目录的「韩老师的辅导员工作台_免安装绿色版.zip」。

说明：
- 自动保留原压缩包中的嵌入式 runtime/ 与免安装版专属脚本（启动/停止/快捷方式等）
- 全量替换 backend/（自动排除 .venv 与 __pycache__）、韩老师工作台_安卓版.apk 与 学生信息导入模板.xlsx
- 严格不打包本地隐私数据（data/、归档资料/、备份/）
- 采用临时文件原子替换，避免中断损坏原压缩包
"""
import os
import zipfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PORTABLE_ZIP = BASE_DIR / "韩老师的辅导员工作台_免安装绿色版.zip"
ROOT_PREFIX = "韩老师的辅导员工作台/"
BACKEND_PREFIX = f"{ROOT_PREFIX}backend/"
APK_ARC = f"{ROOT_PREFIX}韩老师工作台_安卓版.apk"
TPL_ARC = f"{ROOT_PREFIX}学生信息导入模板.xlsx"

BACKEND_DIR = BASE_DIR / "backend"
APK_SRC = BASE_DIR / "韩老师工作台_安卓版.apk"
TPL_SRC = BASE_DIR / "学生信息导入模板.xlsx"

BACKEND_TOP_FILES = ("app_icon.ico", "launcher.py", "requirements.txt")
BACKEND_SUBDIRS = ("app", "static")
SKIP_DIR_NAMES = {"__pycache__", ".venv", ".pytest_cache"}
SKIP_SUFFIXES = {".pyc", ".pyo"}


def iter_backend_files():
    for fname in BACKEND_TOP_FILES:
        p = BACKEND_DIR / fname
        if p.exists() and p.is_file():
            yield p, f"{BACKEND_PREFIX}{fname}"

    for sub in BACKEND_SUBDIRS:
        sub_dir = BACKEND_DIR / sub
        if not sub_dir.exists():
            continue
        for root, dirs, files in os.walk(sub_dir):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIR_NAMES)
            root_path = Path(root)
            for fname in sorted(files):
                p = root_path / fname
                if p.suffix.lower() in SKIP_SUFFIXES:
                    continue
                rel = p.relative_to(BACKEND_DIR).as_posix()
                yield p, f"{BACKEND_PREFIX}{rel}"


def update_portable_zip():
    if not PORTABLE_ZIP.exists():
        raise FileNotFoundError(f"未找到原绿色版压缩包：{PORTABLE_ZIP}")

    tmp_zip = PORTABLE_ZIP.with_suffix(".zip.tmp")
    if tmp_zip.exists():
        tmp_zip.unlink()

    kept_count = 0
    updated_backend = 0

    try:
        with zipfile.ZipFile(PORTABLE_ZIP, "r") as zin, zipfile.ZipFile(
            tmp_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
        ) as zout:
            # 1. 复制保留项（runtime/、绿色版启动脚本、使用说明等）
            for info in zin.infolist():
                name = info.filename
                if name.startswith(BACKEND_PREFIX):
                    continue
                if name == APK_ARC and APK_SRC.exists():
                    continue
                if name == TPL_ARC and TPL_SRC.exists():
                    continue
                # 严禁夹带任何隐私数据目录
                if any(
                    name.startswith(f"{ROOT_PREFIX}{priv}")
                    for priv in ("data/", "归档资料/", "备份/")
                ):
                    continue
                data = zin.read(name)
                zout.writestr(info, data)
                kept_count += 1

            # 2. 写入最新 backend/（含最新 backend/static、backend/app、mobile_workbench.html、APK）
            for src_path, arc_name in iter_backend_files():
                zout.write(src_path, arcname=arc_name)
                updated_backend += 1

            # 3. 写入最新安卓 APK 与导入模板
            if APK_SRC.exists():
                zout.write(APK_SRC, arcname=APK_ARC)
            if TPL_SRC.exists():
                zout.write(TPL_SRC, arcname=TPL_ARC)

        # 完整性校验：确保压缩包结构完整且无坏文件
        with zipfile.ZipFile(tmp_zip, "r") as zcheck:
            bad = zcheck.testzip()
            if bad is not None:
                raise RuntimeError(f"压缩包校验失败，损坏条目：{bad}")
            names = set(zcheck.namelist())
            assert f"{BACKEND_PREFIX}app/main.py" in names
            assert f"{BACKEND_PREFIX}static/index.html" in names
            assert f"{BACKEND_PREFIX}app/assets/mobile_workbench.html" in names
            assert APK_ARC in names

        os.replace(tmp_zip, PORTABLE_ZIP)
    except Exception:
        if tmp_zip.exists():
            tmp_zip.unlink()
        raise

    size_mb = PORTABLE_ZIP.stat().st_size / (1024 * 1024)
    print(
        f"PORTABLE_ZIP_UPDATED: {PORTABLE_ZIP.name} "
        f"({size_mb:.2f} MB | preserved={kept_count}, backend_files={updated_backend})"
    )


if __name__ == "__main__":
    update_portable_zip()
