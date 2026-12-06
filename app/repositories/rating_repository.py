# -*- coding: utf-8 -*-
"""评分数据访问层（供美食模块跨模块调用）。"""
from sqlalchemy import func

from app.models import Rating
from app.repositories.base_repository import BaseRepository


class RatingRepository(BaseRepository):
    """提供评分统计能力。"""

    def find_by_id(self, entity_id):
        return self.session.get(Rating, entity_id)

    def list_by_user(self, user_id):
        """某用户的全部评分记录（个性化推荐用）。"""
        return self.session.query(Rating).filter(Rating.user_id == user_id).all()

    def find_by_user_and_food(self, user_id, food_id):
        """查某用户对某菜品的评分，没有则返回 None。"""
        return (
            self.session.query(Rating)
            .filter(Rating.user_id == user_id, Rating.food_id == food_id)
            .first()
        )

    def avg_score(self, food_id):
        """单条美食的平均分，无评分时返回 0.0。"""
        value = (
            self.session.query(func.avg(Rating.score))
            .filter(Rating.food_id == food_id)
            .scalar()
        )
        return round(float(value), 1) if value is not None else 0.0

    def avg_scores_for(self, food_ids):
        """批量查询多条美食的平均分，避免列表页 N+1 查询。"""
        if not food_ids:
            return {}
        rows = (
            self.session.query(Rating.food_id, func.avg(Rating.score))
            .filter(Rating.food_id.in_(food_ids))
            .group_by(Rating.food_id)
            .all()
        )
        return {food_id: round(float(avg), 1) for food_id, avg in rows}

    def count_by_food(self, food_id):
        """某条美食的评分人数。"""
        return (
            self.session.query(func.count(Rating.rating_id))
            .filter(Rating.food_id == food_id)
            .scalar()
            or 0
        )
