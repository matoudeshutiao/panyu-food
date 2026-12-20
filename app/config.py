# -*- coding: utf-8 -*-
"""全局配置。"""
import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")


def _load_ai_config():
    """读取 AI 助手配置。

    优先使用 PANYU_AI_* 环境变量；没单独配置时，如果本机 Claude Code 用的是
    DeepSeek（ANTHROPIC_BASE_URL 指向 deepseek），则复用它的密钥，
    省得再单独申请一个 Key。PANYU_AI_KEY=rule 可强制使用本地规则版。
    """
    key = os.environ.get("PANYU_AI_KEY", "").strip()
    base = os.environ.get("PANYU_AI_BASE", "").strip()
    model = os.environ.get("PANYU_AI_MODEL", "").strip()

    if key.lower() in ("rule", "off", "none"):
        return base or "https://api.deepseek.com/v1", "", model or "deepseek-flash"

    cc_base = os.environ.get("ANTHROPIC_BASE_URL", "")
    cc_token = os.environ.get("ANTHROPIC_AUTH_TOKEN", "")
    if not cc_token:
        try:
            path = os.path.join(os.path.expanduser("~"), ".claude", "settings.json")
            with open(path, encoding="utf-8") as stream:
                env = json.load(stream).get("env", {})
            cc_base = cc_base or env.get("ANTHROPIC_BASE_URL", "")
            cc_token = env.get("ANTHROPIC_AUTH_TOKEN", "")
        except Exception:
            pass

    if not key and cc_token and "deepseek" in cc_base:
        key = cc_token
        if not base:
            base = "https://api.deepseek.com/v1"

    return (
        base or "https://api.deepseek.com/v1",
        key,
        model or "deepseek-flash",
    )


_AI_BASE, _AI_KEY, _AI_MODEL = _load_ai_config()


class Config:
    """应用默认配置。"""

    # SQLite 数据库文件路径（统一使用正斜杠，兼容 Windows）
    SQLALCHEMY_DATABASE_URI = (
        "sqlite:///" + os.path.join(DATA_DIR, "panyu_food.db").replace("\\", "/")
    )
    SQLALCHEMY_ECHO = False

    # 登录令牌配置（生产环境请通过环境变量覆盖）
    SECRET_KEY = os.environ.get(
        "PANYU_SECRET_KEY", "panyu-food-dev-secret-change-me-please-32bytes"
    )
    JWT_EXPIRES_HOURS = 24

    # AI 美食助手（OpenAI 兼容接口；无可用 Key 时自动使用本地规则版）
    AI_API_BASE = _AI_BASE
    AI_API_KEY = _AI_KEY
    AI_MODEL = _AI_MODEL
    AI_TIMEOUT = 30
