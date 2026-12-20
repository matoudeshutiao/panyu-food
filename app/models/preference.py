# -*- coding: utf-8 -*-
"""用户饮食偏好实体（素食开关 + 忌口标签）。"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String

from app.models.base import Base


class UserPreference(Base):
    """用户的饮食偏好，与用户一对一。"""

    __tablename__ = "user_preference"

    user_id = Column(
        Integer, ForeignKey("user.user_id"), primary_key=True, nullable=False
    )
    vegan = Column(Integer, nullable=False, default=0)  # 1 素食 / 0 否
    avoid_tags = Column(String(200))  # 分号分隔的忌口标签，如“重口;低卡”
    like_tags = Column(String(200))  # 分号分隔的偏好标签，如“清淡;高蛋白”
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    def __repr__(self):
        return f"<UserPreference user={self.user_id} vegan={self.vegan}>"
