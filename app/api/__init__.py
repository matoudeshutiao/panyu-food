# -*- coding: utf-8 -*-
"""接口层导出。"""
from app.api.ai_api import ai_bp
from app.api.auth_api import auth_bp
from app.api.comment_api import comment_bp
from app.api.favorite_api import favorite_bp
from app.api.food_api import food_bp
from app.api.history_api import history_bp
from app.api.preference_api import preference_bp
from app.api.recommend_api import recommend_bp

__all__ = [
    "food_bp",
    "auth_bp",
    "recommend_bp",
    "comment_bp",
    "favorite_bp",
    "history_bp",
    "preference_bp",
    "ai_bp",
]
