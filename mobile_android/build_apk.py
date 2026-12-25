"""
零 Gradle 依赖：直接调用本机 Android SDK (aapt2 + javac + d8 + zipalign + apksigner)
编译并正式签名原生安卓安装包「韩老师工作台_安卓版.apk」。
注：Windows 版 aapt2 不支持中文路径，构建阶段自动在纯 ASCII 临时目录完成编译与签名，再回拷成品 APK。
"""
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

BASE_DIR = Path(r"e:\辅导员工作台制作")
PROJ_DIR = BASE_DIR / "mobile_android"
ASSETS_HTML_SRC = BASE_DIR / "backend" / "app" / "assets" / "mobile_workbench.html"
ASSETS_HTML_DST = PROJ_DIR / "assets" / "mobile_workbench.html"
KEYSTORE_PATH = PROJ_DIR / "han_workbench.jks"
KEY_ALIAS = "han_workbench"
KEY_PASS = "HanWorkbench2026!"

ANDROID_SDK = Path(r"C:\Users\15568\AppData\Local\Android\Sdk")
PLATFORM_JAR = ANDROID_SDK / "platforms" / "android-36" / "android.jar"
BUILD_TOOLS = ANDROID_SDK / "build-tools" / "36.0.0"
AAPT2 = BUILD_TOOLS / "aapt2.exe"
D8 = BUILD_TOOLS / "d8.bat"
ZIPALIGN = BUILD_TOOLS / "zipalign.exe"
APKSIGNER = BUILD_TOOLS / "apksigner.bat"

OUT_APK_ROOT = BASE_DIR / "韩老师工作台_安卓版.apk"
OUT_APK_ASSETS = BASE_DIR / "backend" / "app" / "assets" / "韩老师工作台_安卓版.apk"


def run(cmd, cwd=None):
    print(">>", " ".join(str(c) for c in cmd))
    res = subprocess.run(
        [str(c) for c in cmd],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.stdout.strip():
        print(res.stdout.strip())
    if res.returncode != 0:
        if res.stderr.strip():
            print(res.stderr.strip(), file=sys.stderr)
        raise RuntimeError(f"Command failed ({res.returncode}): {cmd[0]}")
    return res


def _sdf_rounded_box(px, py, cx, cy, hx, hy, r):
    qx = abs(px - cx) - (hx - r)
    qy = abs(py - cy) - (hy - r)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r


def make_png_icon(size: int, out_path: Path):
    """生成抗锯齿 Apple 极简黑白风格图标（#1D1D1F 纯黑圆角方徽 + 极简纯白书页与书脊线条）"""
    rows = []
    half = size / 2.0
    bg_r, bg_g, bg_b = 29, 29, 31  # Apple 墨黑 #1D1D1F
    pad = size * 0.04
    box_half = half - pad
    corner_r = size * 0.22

    # 书本与书签几何参数（归一化坐标 [0, 1]）
    def sample(nx, ny):
        # 1. 外层圆角方徽 SDF
        d_outer = _sdf_rounded_box(nx * size, ny * size, half, half, box_half, box_half, corner_r)
        if d_outer > 0.75:
            return (0.0, 0.0, 0.0, 0.0)
        alpha_outer = max(0.0, min(1.0, 0.5 - d_outer))

        r, g, b = float(bg_r), float(bg_g), float(bg_b)

        # 2. 极淡内框线
        d_inner = _sdf_rounded_box(nx * size, ny * size, half, half, box_half - size * 0.065, box_half - size * 0.065, corner_r * 0.72)
        if abs(d_inner) < 1.1:
            t = max(0.0, 1.0 - abs(d_inner) / 1.1) * 0.14
            r = r * (1 - t) + 255 * t
            g = g * (1 - t) + 255 * t
            b = b * (1 - t) + 255 * t

        # 3. 极简白色书册线框 + 中脊 + 书页横纹
        d_book = _sdf_rounded_box(nx, ny, 0.50, 0.50, 0.24, 0.26, 0.045)
        stroke = 0.022
        is_book_stroke = abs(d_book) < stroke

        # 左侧竖脊线（装订线）
        is_spine = (abs(nx - 0.36) < 0.018) and (0.25 <= ny <= 0.75)

        # 右侧三条简洁横纹（工作记录条目）
        is_line1 = (0.43 <= nx <= 0.65) and (abs(ny - 0.39) < 0.017)
        is_line2 = (0.43 <= nx <= 0.65) and (abs(ny - 0.50) < 0.017)
        is_line3 = (0.43 <= nx <= 0.58) and (abs(ny - 0.61) < 0.017)

        # 右上角柔白小书签角标
        is_bookmark = (0.58 <= nx <= 0.65) and (0.24 <= ny <= 0.33)

        if is_bookmark:
            r, g, b = 210.0, 210.0, 215.0  # Apple 银灰
        elif is_book_stroke or is_spine or is_line1 or is_line2 or is_line3:
            r, g, b = 245.0, 245.0, 247.0

        return (r, g, b, alpha_outer)

    # 2x2 超采样抗锯齿
    offsets = (-0.25, 0.25)
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            sr = sg = sb = sa = 0.0
            for oy in offsets:
                for ox in offsets:
                    r, g, b, a = sample((x + 0.5 + ox) / size, (y + 0.5 + oy) / size)
                    sr += r * a
                    sg += g * a
                    sb += b * a
                    sa += a
            if sa > 1e-6:
                r = int(round(sr / sa))
                g = int(round(sg / sa))
                b = int(round(sb / sa))
                a = int(round((sa / 4.0) * 255))
            else:
                r = g = b = a = 0
            row.extend([r, g, b, a])
        rows.append(bytes(row))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = b"".join(rows)
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(png)


def ensure_keystore(ks_path: Path):
    if ks_path.exists():
        return
    run([
        "keytool", "-genkeypair", "-v",
        "-keystore", ks_path,
        "-storetype", "PKCS12",
        "-alias", KEY_ALIAS,
        "-keyalg", "RSA",
        "-keysize", "2048",
        "-validity", "10000",
        "-storepass", KEY_PASS,
        "-keypass", KEY_PASS,
        "-dname", "CN=HanCounselorWorkbench, OU=CounselorTools, O=Personal, L=Beijing, ST=Beijing, C=CN",
    ])


def main():
    assert PLATFORM_JAR.exists(), f"Missing {PLATFORM_JAR}"
    assert AAPT2.exists(), f"Missing {AAPT2}"
    assert ASSETS_HTML_SRC.exists(), f"Missing {ASSETS_HTML_SRC}"

    # 1. 更新工程资产与图标
    ASSETS_HTML_DST.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ASSETS_HTML_SRC, ASSETS_HTML_DST)
    make_png_icon(144, PROJ_DIR / "res" / "mipmap-xxhdpi" / "ic_launcher.png")
    make_png_icon(192, PROJ_DIR / "res" / "mipmap-xxxhdpi" / "ic_launcher.png")

    # 2. 在纯 ASCII 临时目录完成全部编译、打包、对齐与签名（避开 Windows aapt2 中文路径限制）
    stage = Path(tempfile.gettempdir()) / "han_workbench_apk_build"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True, exist_ok=True)

    shutil.copy2(PROJ_DIR / "AndroidManifest.xml", stage / "AndroidManifest.xml")
    shutil.copytree(PROJ_DIR / "res", stage / "res")
    shutil.copytree(PROJ_DIR / "assets", stage / "assets")
    shutil.copytree(PROJ_DIR / "src", stage / "src")

    stage_ks = stage / "han_workbench.jks"
    if KEYSTORE_PATH.exists():
        shutil.copy2(KEYSTORE_PATH, stage_ks)
    else:
        ensure_keystore(stage_ks)
        shutil.copy2(stage_ks, KEYSTORE_PATH)

    gen_dir = stage / "gen"
    cls_dir = stage / "classes"
    dex_dir = stage / "dex"
    gen_dir.mkdir()
    cls_dir.mkdir()
    dex_dir.mkdir()

    # 3. aapt2 compile 资源
    res_zip = stage / "res.zip"
    run([AAPT2, "compile", "--dir", stage / "res", "-o", res_zip], cwd=stage)

    # 4. aapt2 link 生成基础 APK 与 R.java
    base_apk = stage / "base.apk"
    run([
        AAPT2, "link",
        "-o", base_apk,
        "-I", PLATFORM_JAR,
        "--manifest", stage / "AndroidManifest.xml",
        "-A", stage / "assets",
        "--java", gen_dir,
        "--min-sdk-version", "26",
        "--target-sdk-version", "35",
        "--version-code", "10",
        "--version-name", "1.6.0",
        res_zip,
    ], cwd=stage)

    # 5. javac 编译 Java 源码 + R.java
    java_files = list((stage / "src").rglob("*.java")) + list(gen_dir.rglob("*.java"))
    run([
        "javac",
        "-encoding", "UTF-8",
        "--release", "11",
        "-cp", PLATFORM_JAR,
        "-d", cls_dir,
        *java_files,
    ], cwd=stage)

    # 6. d8 将 .class 打包为 classes.dex
    class_files = list(cls_dir.rglob("*.class"))
    run([
        D8,
        "--release",
        "--min-api", "26",
        "--lib", PLATFORM_JAR,
        "--output", dex_dir,
        *class_files,
    ], cwd=stage)
    dex_file = dex_dir / "classes.dex"
    assert dex_file.exists(), "classes.dex not generated"

    # 7. 将 classes.dex 合并进未签名 APK
    unsigned_apk = stage / "unsigned.apk"
    shutil.copy2(base_apk, unsigned_apk)
    with zipfile.ZipFile(unsigned_apk, "a", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(dex_file, arcname="classes.dex")

    # 8. zipalign 对齐
    aligned_apk = stage / "aligned.apk"
    run([ZIPALIGN, "-f", "-p", "4", unsigned_apk, aligned_apk], cwd=stage)

    # 9. apksigner 正式 v1+v2+v3 签名
    signed_apk = stage / "signed.apk"
    run([
        APKSIGNER, "sign",
        "--ks", stage_ks,
        "--ks-key-alias", KEY_ALIAS,
        "--ks-pass", f"pass:{KEY_PASS}",
        "--key-pass", f"pass:{KEY_PASS}",
        "--v1-signing-enabled", "true",
        "--v2-signing-enabled", "true",
        "--v3-signing-enabled", "true",
        "--out", signed_apk,
        aligned_apk,
    ], cwd=stage)

    # 10. apksigner 验签
    run([APKSIGNER, "verify", "--verbose", signed_apk], cwd=stage)

    # 11. 复制成品 APK 到根目录和后端 assets
    OUT_APK_ASSETS.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(signed_apk, OUT_APK_ROOT)
    shutil.copy2(signed_apk, OUT_APK_ASSETS)

    size_kb = OUT_APK_ROOT.stat().st_size / 1024
    print(f"\nAPK_BUILD_SUCCESS: {OUT_APK_ROOT} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
