import json
import re
from typing import Any, Dict, List, Optional

import httpx

from app.database import db_session

AI_PRESETS = {
    "deepseek": {
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
    },
    "qwen": {
        "name": "通义千问 (阿里云百炼)",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
    },
    "kimi": {
        "name": "Kimi (月之暗面)",
        "base_url": "https://api.moonshot.cn/v1",
        "model": "moonshot-v1-8k",
    },
    "zhipu": {
        "name": "智谱清言 (GLM)",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4-flash",
    },
}

VISION_PRESETS = {
    "same": {
        "name": "跟随主模型（主模型本身支持看图时选此项）",
        "base_url": "",
        "model": "",
    },
    "zhipu": {
        "name": "智谱视觉 GLM-4V-Flash（免费看图推荐）",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4v-flash",
    },
    "qwen": {
        "name": "通义千问视觉 Qwen-VL-Plus",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-vl-plus",
    },
    "kimi": {
        "name": "Kimi 视觉 Moonshot-Vision",
        "base_url": "https://api.moonshot.cn/v1",
        "model": "moonshot-v1-8k-vision-preview",
    },
    "custom": {
        "name": "自定义兼容 OpenAI 视觉接口（如本地 Ollama）",
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "qwen2.5vl",
    },
}

TEXT_ONLY_MODEL_HINTS = ("deepseek-chat", "deepseek-reasoner")


def _use_env_proxy(url: str) -> bool:
    return not url.startswith(("http://127.0.0.1", "http://localhost", "https://127.0.0.1", "https://localhost"))


def get_ai_config() -> Dict[str, str]:
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT key, value FROM settings
            WHERE key IN (
                'ai_provider', 'ai_base_url', 'ai_api_key', 'ai_model',
                'ai_vision_provider', 'ai_vision_base_url', 'ai_vision_api_key',
                'ai_vision_model', 'ai_privacy_mask'
            )
            """
        ).fetchall()
    cfg = {r["key"]: r["value"] for r in rows}
    return {
        "provider": cfg.get("ai_provider", "deepseek"),
        "base_url": (cfg.get("ai_base_url") or "https://api.deepseek.com/v1").rstrip("/"),
        "api_key": (cfg.get("ai_api_key") or "").strip(),
        "model": (cfg.get("ai_model") or "deepseek-chat").strip(),
        "vision_provider": (cfg.get("ai_vision_provider") or "same").strip(),
        "vision_base_url": (cfg.get("ai_vision_base_url") or "").rstrip("/"),
        "vision_api_key": (cfg.get("ai_vision_api_key") or "").strip(),
        "vision_model": (cfg.get("ai_vision_model") or "").strip(),
        "privacy_mask": cfg.get("ai_privacy_mask", "1") != "0",
    }


def get_vision_config() -> Dict[str, Any]:
    """返回视觉看图模型配置，以及是否与主模型独立分轨。"""
    cfg = get_ai_config()
    vp = cfg["vision_provider"]
    if vp != "same" and cfg["vision_base_url"] and cfg["vision_model"]:
        key = cfg["vision_api_key"] or cfg["api_key"]
        return {
            "separate": True,
            "provider": vp,
            "base_url": cfg["vision_base_url"],
            "api_key": key,
            "model": cfg["vision_model"],
        }
    return {
        "separate": False,
        "provider": cfg["provider"],
        "base_url": cfg["base_url"],
        "api_key": cfg["api_key"],
        "model": cfg["model"],
    }


def is_text_only_model(model_name: str) -> bool:
    low = (model_name or "").strip().lower()
    return any(low == h or low.startswith(h + "-") for h in TEXT_ONLY_MODEL_HINTS)


def has_ai_key() -> bool:
    return bool(get_ai_config()["api_key"])


def chat_completion(
    messages: List[Dict[str, Any]],
    temperature: float = 0.7,
    max_tokens: int = 3000,
    timeout: float = 60.0,
    override_cfg: Optional[Dict[str, str]] = None,
) -> str:
    """调用兼容 OpenAI 协议的大模型接口（支持纯文本与多模态图片消息）。"""
    cfg = override_cfg or get_ai_config()
    api_key = (cfg.get("api_key") or "").strip()
    base_url = (cfg.get("base_url") or "").rstrip("/")
    model = (cfg.get("model") or "").strip()
    if not api_key and not base_url.startswith(("http://127.0.0.1", "http://localhost")):
        raise RuntimeError("尚未配置大模型 API Key，请先在「系统设置」中填写。")

    url = f"{base_url}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    with httpx.Client(timeout=timeout, trust_env=_use_env_proxy(url)) as client:
        resp = client.post(url, headers=headers, json=payload)
        if resp.status_code >= 400:
            raise RuntimeError(f"大模型接口返回错误 ({resp.status_code})：{resp.text[:260]}")
        data = resp.json()
    try:
        content = data["choices"][0]["message"]["content"]
        if isinstance(content, list):
            return "\n".join(str(p.get("text", "")) for p in content if isinstance(p, dict)).strip()
        return str(content or "").strip()
    except (KeyError, IndexError, TypeError) as e:
        raise RuntimeError(f"大模型返回格式异常：{e}")


def vision_chat_completion(
    messages: List[Dict[str, Any]],
    temperature: float = 0.3,
    max_tokens: int = 2400,
    timeout: float = 75.0,
) -> str:
    """调用视觉看图模型；若主模型为 DeepSeek 纯文本模型且未配置独立视觉模型，给出清晰指引。"""
    vcfg = get_vision_config()
    if not vcfg["separate"] and is_text_only_model(vcfg["model"]):
        raise RuntimeError(
            "当前主模型（DeepSeek 文字版）不支持直接识别照片。请前往「系统设置 → 视觉看图模型」配置免费智谱 GLM-4V-Flash 或通义千问 Qwen-VL-Plus 后即可传图识别。"
        )
    return chat_completion(
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
        timeout=timeout,
        override_cfg={
            "base_url": vcfg["base_url"],
            "api_key": vcfg["api_key"],
            "model": vcfg["model"],
        },
    )


def extract_json_block(text: str) -> Any:
    """从大模型文本中容错提取 JSON 对象或数组。"""
    cleaned = text.strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if m:
        cleaned = m.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        for left, right in [("{", "}"), ("[", "]")]:
            i = cleaned.find(left)
            j = cleaned.rfind(right)
            if i != -1 and j > i:
                try:
                    return json.loads(cleaned[i : j + 1])
                except json.JSONDecodeError:
                    continue
        raise ValueError("无法解析大模型返回的 JSON 内容")
