# -*- coding: utf-8 -*-
"""应用工厂：创建 Flask 实例、初始化数据库并注册蓝图。"""
import os

from flask import Flask

from app.config import Config, DATA_DIR
from app.extensions import init_engine
from app.models.base import Base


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
    app.register_blueprint(web_bp)

    return app
