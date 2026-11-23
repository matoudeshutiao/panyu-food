# -*- coding: utf-8 -*-
"""评论实体（属于评分评论模块）。"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String

from app.models.base import Base


class Comment(Base):
    """用户对美食的评论，status 控制是否展示。"""

    __tablename__ = "comment"

    comment_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    food_id = Column(Integer, ForeignKey("food.food_id"), nullable=False, index=True)
    content = Column(String(500), nullable=False)
    status = Column(Integer, nullable=False, default=1)  # 1 正常 / 0 已隐藏
    created_at = Column(DateTime, default=datetime.now)

    def __repr__(self):
        return f"<Comment {self.comment_id} food={self.food_id}>"
