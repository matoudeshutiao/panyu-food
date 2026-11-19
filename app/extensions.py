# -*- coding: utf-8 -*-
"""数据库引擎与会话管理。

把引擎和会话统一放在这里，避免各模块重复创建连接。
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker

engine = None
db_session = None


def init_engine(uri, echo=False):
    """初始化全局引擎与会话工厂（重复调用时只初始化一次）。"""
    global engine, db_session
    if engine is None:
        engine = create_engine(uri, echo=echo)
        db_session = scoped_session(sessionmaker(bind=engine))
    return engine


def reset_engine(uri, echo=False):
    """重建引擎，主要供测试使用。"""
    global engine, db_session
    if db_session is not None:
        db_session.remove()
    engine = create_engine(uri, echo=echo)
    db_session = scoped_session(sessionmaker(bind=engine))
    return engine
