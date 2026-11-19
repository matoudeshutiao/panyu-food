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
