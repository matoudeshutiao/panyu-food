# -*- coding: utf-8 -*-
"""浏览历史实体（用户与美食的访问记录）。"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, UniqueConstraint

from app.models.base import Base


class History(Base):
    """用户浏览记录：同一菜品只保留一条，重复浏览更新时间。"""

    __tablename__ = "history"
    __table_args__ = (
        UniqueConstraint("user_id", "food_id", name="uq_history_user_food"),
    )

    history_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    food_id = Column(Integer, ForeignKey("food.food_id"), nullable=False, index=True)
    viewed_at = Column(DateTime, default=datetime.now)

    def __repr__(self):
        return f"<History user={self.user_id} food={self.food_id}>"
