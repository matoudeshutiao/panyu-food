# -*- coding: utf-8 -*-
"""应用工厂：创建 Flask 实例、初始化数据库并注册蓝图。"""
import os

from flask import Flask
from sqlalchemy import inspect, text

from app.config import Config, DATA_DIR
from app.extensions import init_engine
from app.models.base import Base


def _ensure_user_status_column(engine):
    """旧版数据库缺少 user.status 列时自动补列，避免重新初始化丢数据。"""
    columns = {col["name"] for col in inspect(engine).get_columns("user")}
    if "status" not in columns:
        with engine.begin() as conn:
            conn.execute(
                text("ALTER TABLE user ADD COLUMN status INTEGER NOT NULL DEFAULT 1")
            )


def _ensure_user_preference_columns(engine):
    """旧版数据库的 user_preference 表缺少 like_tags 列时自动补齐。"""
    inspector = inspect(engine)
    if "user_preference" not in inspector.get_table_names():
        return
    columns = {col["name"] for col in inspector.get_columns("user_preference")}
    if "like_tags" not in columns:
        with engine.begin() as conn:
            conn.execute(
                text("ALTER TABLE user_preference ADD COLUMN like_tags VARCHAR(200)")
            )


def create_app(config_object=Config):
    """创建并配置 Flask 应用。"""
    app = Flask(__name__)
    app.config.from_object(config_object)

    # 保证 data 目录存在
    os.makedirs(DATA_DIR, exist_ok=True)

    # 中文返回原文，不转义为 \uXXXX
    app.json.ensure_ascii = False

    engine = init_engine(
        app.config["SQLALCHEMY_DATABASE_URI"],
        echo=app.config.get("SQLALCHEMY_ECHO", False),
    )
    Base.metadata.create_all(engine)
    _ensure_user_status_column(engine)
    _ensure_user_preference_columns(engine)

    # 每个请求结束后释放 ORM 会话，避免长驻进程缓存旧数据（如外部重建数据库后读到旧标签）
    @app.teardown_appcontext
    def _release_db_session(exception=None):
        from app import extensions

        if extensions.db_session is not None:
            extensions.db_session.remove()

    from app.api.ai_api import ai_bp
    from app.api.auth_api import auth_bp
    from app.api.comment_api import comment_bp
    from app.api.favorite_api import favorite_bp
    from app.api.food_api import food_bp
    from app.api.history_api import history_bp
    from app.api.preference_api import preference_bp
    from app.api.recommend_api import recommend_bp
    from app.web.views import web_bp

    app.register_blueprint(food_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(recommend_bp)
    app.register_blueprint(comment_bp)
    app.register_blueprint(favorite_bp)
    app.register_blueprint(history_bp)
    app.register_blueprint(preference_bp)
    app.register_blueprint(ai_bp)
    app.register_blueprint(web_bp)

    return app
