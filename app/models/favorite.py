# -*- coding: utf-8 -*-
"""收藏实体（用户与美食的多对多关系）。"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, UniqueConstraint

from app.models.base import Base


class Favorite(Base):
    """用户收藏的美食，同一用户同一菜品只存一条。"""

    __tablename__ = "favorite"
    __table_args__ = (
        UniqueConstraint("user_id", "food_id", name="uq_favorite_user_food"),
    )

    favorite_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    food_id = Column(Integer, ForeignKey("food.food_id"), nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.now)

    def __repr__(self):
        return f"<Favorite user={self.user_id} food={self.food_id}>"
