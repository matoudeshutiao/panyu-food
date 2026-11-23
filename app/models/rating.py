# -*- coding: utf-8 -*-
"""评分实体（属于评分评论模块，美食模块通过接口读取其平均分）。"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, UniqueConstraint

from app.models.base import Base


class Rating(Base):
    """用户对美食的评分，评分范围 1~5 星。"""

    __tablename__ = "rating"
    # 同一用户对同一菜品只保留一条评分，重复提交视为修改
    __table_args__ = (
        UniqueConstraint("user_id", "food_id", name="uq_rating_user_food"),
    )

    rating_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False)
    food_id = Column(Integer, ForeignKey("food.food_id"), nullable=False, index=True)
    score = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.now)

    def __repr__(self):
        return f"<Rating food={self.food_id} score={self.score}>"
