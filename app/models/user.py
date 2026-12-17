# -*- coding: utf-8 -*-
"""用户实体。"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String

from app.models.base import Base


class User(Base):
    """系统用户，role 区分学生与管理员。"""

    __tablename__ = "user"

    user_id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), nullable=False, unique=True)
    password = Column(String(255), nullable=False)  # 仅存哈希，不存明文
    email = Column(String(100), unique=True)
    role = Column(Integer, nullable=False, default=0)  # 0 学生 / 1 管理员
    status = Column(Integer, nullable=False, default=1)  # 1 正常 / 0 已禁用
    created_at = Column(DateTime, default=datetime.now)

    def __repr__(self):
        return f"<User {self.user_id}: {self.username}>"
