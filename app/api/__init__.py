# -*- coding: utf-8 -*-
"""接口层导出。"""
from app.api.auth_api import auth_bp
from app.api.food_api import food_bp

__all__ = ["food_bp", "auth_bp"]
