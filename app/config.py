# -*- coding: utf-8 -*-
"""全局配置。"""
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")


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

    # AI 美食助手（OpenAI 兼容接口；未配置 PANYU_AI_KEY 时自动使用本地规则版）
    AI_API_BASE = os.environ.get("PANYU_AI_BASE", "https://api.deepseek.com/v1")
    AI_API_KEY = os.environ.get("PANYU_AI_KEY", "")
    AI_MODEL = os.environ.get("PANYU_AI_MODEL", "deepseek-chat")
    AI_TIMEOUT = 30
