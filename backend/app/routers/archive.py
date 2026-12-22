import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.config import ARCHIVE_DIR

router = APIRouter(prefix="/api/archive", tags=["archive"])

# 严格按照第一类 01~07 结构定义的初始目录与用途说明
ARCHIVE_STRUCTURE = {
    "01-常规工作材料归档": {
        "01-思想理论教育和价值引领": {
            "desc": "主题班会方案与记录、思政教育材料、学生思想动态调研、价值引领活动记录",
            "local_only": False,
        },
        "02-党团和班级建设": {
            "desc": "班委选举与培养记录、团支部活动方案与记录、班级制度建设",
            "local_only": False,
        },
        "03-学风建设": {
            "desc": "学风建设方案、考勤汇总、学业预警记录、学习经验交流会记录、学风督导材料",
            "local_only": False,
        },
        "04-学生日常事务管理": {
            "desc": "请假审批存根、奖助学金评定材料、评优评先记录、宿舍管理记录、通知公告与家长信",
            "local_only": False,
        },
        "05-心理健康教育与咨询": {
            "desc": "心理排查记录、谈心谈话记录、心理危机干预记录、心理健康活动记录",
            "local_only": True,
        },
        "06-网络思想政治教育": {
            "desc": "网络思政平台运营记录、线上主题教育记录、网络舆情引导材料",
            "local_only": True,
        },
        "07-校园危机事件应对": {
            "desc": "突发事件处理记录、应急预案、事件报告及跟进材料",
            "local_only": True,
        },
        "08-职业规划与就业创业指导": {
            "desc": "就业指导记录、生涯规划辅导记录、就业数据追踪、创业指导材料",
            "local_only": False,
        },
        "09-理论和实践研究": {
            "desc": "发表论文、课题立项与结题、调研报告、工作研究文章",
            "local_only": False,
        },
        "工作汇报": {
            "desc": "周报、月报、学期总结、年度述职（跨九大职责汇总）",
            "local_only": False,
        },
        "会议纪要": {
            "desc": "学院会议、年级会议、班委会议（跨九大职责汇总）",
            "local_only": False,
        },
        "竞赛指导": {
            "desc": "创新创业类（互联网+/挑战杯/三创赛等）、职业规划与就业类、社会实践与志愿服务类、文化艺术类、学术科技类、思政与理论类",
            "local_only": False,
        },
    },
    "02-素质能力与学习晋升": {
        "辅导员素能大赛": {
            "desc": "备赛资料、赛事文件、成果记录、案例分析库",
            "local_only": False,
        },
        "职称评定": {
            "desc": "评审材料、述职报告、业绩汇总",
            "local_only": False,
        },
        "课题研究": {
            "desc": "课题申报书、论文草稿、研究资料",
            "local_only": False,
        },
        "培训学习": {
            "desc": "培训笔记、学习心得、证书归档",
            "local_only": False,
        },
    },
    "03-数据分析": {
        "学生信息": {
            "desc": "学生台账、重点关注名单、谈心谈话记录",
            "local_only": True,
        },
        "问卷调研": {
            "desc": "满意度调查、需求调研、活动反馈",
            "local_only": False,
        },
        "工作台账": {
            "desc": "日常工作记录、突发事件处理记录",
            "local_only": False,
        },
    },
    "04-小红书运营": {
        "选题库": {
            "desc": "辅导员日常、教育方法论、职场成长、生活方式",
            "local_only": False,
        },
        "图文素材": {
            "desc": "封面设计、配图、排版模板",
            "local_only": False,
        },
        "短视频脚本": {
            "desc": "脚本撰写、分镜设计、拍摄计划",
            "local_only": False,
        },
        "数据复盘": {
            "desc": "周度/月度数据、爆款分析、粉丝画像",
            "local_only": False,
        },
        "店铺管理": {
            "desc": "商品上架、订单记录、客服话术、选品策略",
            "local_only": False,
        },
    },
    "05-内容创作": {
        "微信公众号": {
            "desc": "文章草稿、已发布归档、封面素材",
            "local_only": False,
        },
        "排版素材": {
            "desc": "通用排版模板、配色方案、字体规范",
            "local_only": False,
        },
        "跨平台分发": {
            "desc": "多平台内容适配、发布计划表",
            "local_only": False,
        },
    },
    "06-教学辅助": {
        "创新创业": {
            "desc": "教案、教学案例、课堂活动设计、PPT、学生作业",
            "local_only": False,
        },
        "就业指导": {
            "desc": "教案、教学案例、课堂活动设计、PPT、学生作业",
            "local_only": False,
        },
        "职业生涯规划": {
            "desc": "教案、教学案例、课堂活动设计、PPT、学生作业",
            "local_only": False,
        },
        "共享资源": {
            "desc": "三门课通用的参考书目、视频、模板",
            "local_only": False,
        },
    },
    "07-模板库": {
        "文档模板": {
            "desc": "工作计划、活动方案、总结报告、通知模板",
            "local_only": False,
        },
        "脚本工具": {
            "desc": "自动化脚本、批量处理工具、数据清洗模板",
            "local_only": False,
        },
    },
}

LOCAL_ONLY_PREFIXES = {
    "01-常规工作材料归档/05-心理健康教育与咨询",
    "01-常规工作材料归档/06-网络思想政治教育",
    "01-常规工作材料归档/07-校园危机事件应对",
    "03-数据分析/学生信息",
}


def init_archive_dirs():
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    for top_name, children in ARCHIVE_STRUCTURE.items():
        top_path = ARCHIVE_DIR / top_name
        top_path.mkdir(parents=True, exist_ok=True)
        for sub_name in children:
            (top_path / sub_name).mkdir(parents=True, exist_ok=True)


def _normalize_rel(rel_path: str) -> str:
    return rel_path.replace("\\", "/").strip("/")


def _safe_resolve(rel_path: str) -> Path:
    base = ARCHIVE_DIR.resolve()
    rel = _normalize_rel(rel_path)
    target = (base / rel).resolve() if rel else base
    if target != base and base not in target.parents:
        raise HTTPException(status_code=400, detail="非法路径访问")
    return target


def _is_local_only(rel_path: str) -> bool:
    norm = _normalize_rel(rel_path)
    for prefix in LOCAL_ONLY_PREFIXES:
        if norm == prefix or norm.startswith(prefix + "/"):
            return True
    return False


def _get_dir_desc(rel_path: str) -> str:
    norm = _normalize_rel(rel_path)
    parts = norm.split("/") if norm else []
    if len(parts) == 2:
        top, sub = parts
        return ARCHIVE_STRUCTURE.get(top, {}).get(sub, {}).get("desc", "")
    return ""


def _count_files(folder: Path) -> int:
    total = 0
    if not folder.exists():
        return 0
    for _, _, files in os.walk(folder):
        total += len(files)
    return total


def _format_item(p: Path) -> dict:
    base = ARCHIVE_DIR.resolve()
    rel = p.resolve().relative_to(base).as_posix()
    stat = p.stat()
    is_dir = p.is_dir()
    return {
        "name": p.name,
        "path": rel,
        "is_dir": is_dir,
        "ext": "" if is_dir else p.suffix.lower().lstrip("."),
        "size": 0 if is_dir else stat.st_size,
        "modified_at": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M"),
        "mtime": stat.st_mtime,
        "local_only": _is_local_only(rel),
        "desc": _get_dir_desc(rel) if is_dir else "",
    }


def _build_tree(folder: Path, depth: int = 0) -> list:
    nodes = []
    if not folder.exists() or depth > 3:
        return nodes
    base = ARCHIVE_DIR.resolve()
    entries = sorted(
        [p for p in folder.iterdir() if p.is_dir() and not p.name.startswith(".")],
        key=lambda x: x.name,
    )
    for entry in entries:
        rel = entry.resolve().relative_to(base).as_posix()
        nodes.append(
            {
                "name": entry.name,
                "path": rel,
                "local_only": _is_local_only(rel),
                "desc": _get_dir_desc(rel),
                "file_count": _count_files(entry),
                "children": _build_tree(entry, depth + 1),
            }
        )
    return nodes


class PathPayload(BaseModel):
    path: str


class MkdirPayload(BaseModel):
    parent: str = ""
    name: str


class RenamePayload(BaseModel):
    path: str
    new_name: str


@router.get("/tree")
def get_tree(category: Optional[str] = Query(default=None)):
    init_archive_dirs()
    if category:
        target = _safe_resolve(category)
        if not target.exists() or not target.is_dir():
            raise HTTPException(status_code=404, detail="目录不存在")
        return {
            "data": _build_tree(target),
            "root": _normalize_rel(category),
            "total_files": _count_files(target),
        }
    return {
        "data": _build_tree(ARCHIVE_DIR),
        "root": "",
        "total_files": _count_files(ARCHIVE_DIR),
    }


@router.get("/list")
def list_dir(path: str = Query(default="")):
    init_archive_dirs()
    target = _safe_resolve(path)
    if not target.exists() or not target.is_dir():
        raise HTTPException(status_code=404, detail="目录不存在")

    items = []
    for entry in target.iterdir():
        if entry.name.startswith("."):
            continue
        items.append(_format_item(entry))

    # 文件夹在前，文件在后，各自按名称排序
    items.sort(key=lambda x: (not x["is_dir"], x["name"]))
    norm = _normalize_rel(path)
    return {
        "path": norm,
        "local_only": _is_local_only(norm),
        "desc": _get_dir_desc(norm),
        "abs_path": str(target),
        "items": items,
    }


@router.get("/search")
def search_files(q: str = Query(..., min_length=1), scope: str = Query(default="")):
    base_target = _safe_resolve(scope)
    if not base_target.exists():
        return {"items": []}

    keyword = q.strip().lower()
    results = []
    for root, dirs, files in os.walk(base_target):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        root_path = Path(root)
        for name in dirs + files:
            if name.startswith("."):
                continue
            if keyword in name.lower():
                results.append(_format_item(root_path / name))
                if len(results) >= 100:
                    break
        if len(results) >= 100:
            break

    results.sort(key=lambda x: (not x["is_dir"], -x["mtime"]))
    return {"items": results}


@router.get("/recent")
def recent_files(limit: int = Query(default=12, ge=1, le=50)):
    init_archive_dirs()
    all_files = []
    for root, dirs, files in os.walk(ARCHIVE_DIR):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        root_path = Path(root)
        for name in files:
            if name.startswith("."):
                continue
            p = root_path / name
            try:
                all_files.append(_format_item(p))
            except OSError:
                continue
    all_files.sort(key=lambda x: x["mtime"], reverse=True)
    return {"items": all_files[:limit]}


@router.post("/upload")
async def upload_files(
    path: str = Form(default=""),
    files: List[UploadFile] = File(...),
):
    target_dir = _safe_resolve(path)
    if not target_dir.exists() or not target_dir.is_dir():
        raise HTTPException(status_code=404, detail="目标目录不存在")

    saved = []
    for upload in files:
        raw_name = Path(upload.filename or "未命名文件").name
        dest = target_dir / raw_name
        # 若重名，自动附加序号，避免静默覆盖用户已有重要文件
        if dest.exists():
            stem = dest.stem
            suffix = dest.suffix
            idx = 1
            while dest.exists():
                dest = target_dir / f"{stem}({idx}){suffix}"
                idx += 1
        with open(dest, "wb") as f:
            shutil.copyfileobj(upload.file, f)
        saved.append(_format_item(dest))
    return {"ok": True, "items": saved}


@router.post("/mkdir")
def create_folder(payload: MkdirPayload):
    name = payload.name.strip()
    if not name or any(ch in name for ch in r'\/:*?"<>|'):
        raise HTTPException(status_code=400, detail="文件夹名称包含非法字符")
    parent_dir = _safe_resolve(payload.parent)
    new_dir = parent_dir / name
    if new_dir.exists():
        raise HTTPException(status_code=409, detail="同名文件夹已存在")
    new_dir.mkdir(parents=True, exist_ok=False)
    return {"ok": True, "item": _format_item(new_dir)}


@router.post("/rename")
def rename_item(payload: RenamePayload):
    new_name = payload.new_name.strip()
    if not new_name or any(ch in new_name for ch in r'\/:*?"<>|'):
        raise HTTPException(status_code=400, detail="名称包含非法字符")
    src = _safe_resolve(payload.path)
    if not src.exists() or src == ARCHIVE_DIR.resolve():
        raise HTTPException(status_code=404, detail="目标不存在")
    dst = src.parent / new_name
    if dst.exists():
        raise HTTPException(status_code=409, detail="同名文件或文件夹已存在")
    src.rename(dst)
    return {"ok": True, "item": _format_item(dst)}


@router.delete("/item")
def delete_item(path: str = Query(...)):
    target = _safe_resolve(path)
    if not target.exists() or target == ARCHIVE_DIR.resolve():
        raise HTTPException(status_code=404, detail="目标不存在或不可删除")
    if target.is_dir():
        shutil.rmtree(target)
    else:
        target.unlink()
    return {"ok": True}


@router.post("/open")
def open_in_system(payload: PathPayload):
    target = _safe_resolve(payload.path)
    if not target.exists():
        raise HTTPException(status_code=404, detail="文件或文件夹不存在")
    try:
        os.startfile(str(target))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"打开失败：{e}")
    return {"ok": True}


@router.post("/reveal")
def reveal_in_explorer(payload: PathPayload):
    target = _safe_resolve(payload.path)
    if not target.exists():
        raise HTTPException(status_code=404, detail="文件或文件夹不存在")
    try:
        if target.is_file():
            subprocess.Popen(f'explorer /select,"{target}"')
        else:
            subprocess.Popen(["explorer", str(target)])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"无法打开资源管理器：{e}")
    return {"ok": True}


@router.get("/download")
def download_file(path: str = Query(...)):
    target = _safe_resolve(path)
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(str(target), filename=target.name)
