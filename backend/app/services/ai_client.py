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


def get_ai_config() -> Dict[str, str]:
    with db_session() as conn:
        rows = conn.execute(
            "SELECT key, value FROM settings WHERE key IN ('ai_provider', 'ai_base_url', 'ai_api_key', 'ai_model')"
        ).fetchall()
    cfg = {r["key"]: r["value"] for r in rows}
    return {
        "provider": cfg.get("ai_provider", "deepseek"),
        "base_url": (cfg.get("ai_base_url") or "https://api.deepseek.com/v1").rstrip("/"),
        "api_key": (cfg.get("ai_api_key") or "").strip(),
        "model": (cfg.get("ai_model") or "deepseek-chat").strip(),
    }


def has_ai_key() -> bool:
    return bool(get_ai_config()["api_key"])


def chat_completion(
    messages: List[Dict[str, str]],
    temperature: float = 0.7,
    max_tokens: int = 3000,
    timeout: float = 60.0,
    override_cfg: Optional[Dict[str, str]] = None,
) -> str:
    """调用兼容 OpenAI 协议的国内大模型接口。仅用于公开新闻整理、出题与文案辅助。"""
    cfg = override_cfg or get_ai_config()
    api_key = (cfg.get("api_key") or "").strip()
    if not api_key:
        raise RuntimeError("尚未配置大模型 API Key，请先在「系统设置」中填写。")

    url = f"{cfg['base_url'].rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": cfg["model"],
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    with httpx.Client(timeout=timeout) as client:
        resp = client.post(url, headers=headers, json=payload)
        if resp.status_code >= 400:
            raise RuntimeError(f"大模型接口返回错误 ({resp.status_code})：{resp.text[:260]}")
        data = resp.json()
    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError) as e:
        raise RuntimeError(f"大模型返回格式异常：{e}")


def extract_json_block(text: str) -> Any:
    """从大模型文本中容错提取 JSON 对象或数组。"""
    cleaned = text.strip()
    # 优先匹配 ```json ... ``` 代码块
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if m:
        cleaned = m.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # 尝试截取最外层的 {} 或 []
        for left, right in [("{", "}"), ("[", "]")]:
            i = cleaned.find(left)
            j = cleaned.rfind(right)
            if i != -1 and j > i:
                try:
                    return json.loads(cleaned[i : j + 1])
                except json.JSONDecodeError:
                    continue
        raise ValueError("无法解析大模型返回的 JSON 内容")
