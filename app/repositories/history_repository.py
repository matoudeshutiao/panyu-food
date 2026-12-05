# -*- coding: utf-8 -*-
"""浏览历史数据访问层。"""
from app.models import Food, History
from app.repositories.base_repository import BaseRepository


class HistoryRepository(BaseRepository):
    """浏览记录的增删查。"""

    def find_by_id(self, entity_id):
        return self.session.get(History, entity_id)

    def find_by_user_and_food(self, user_id, food_id):
        """查某用户对某菜品的浏览记录，没有则返回 None。"""
        return (
            self.session.query(History)
            .filter(History.user_id == user_id, History.food_id == food_id)
            .first()
        )

    def list_recent(self, user_id, limit=20):
        """最近浏览的上架美食，返回 (美食, 浏览时间) 列表。"""
        return (
            self.session.query(Food, History.viewed_at)
            .join(History, History.food_id == Food.food_id)
            .filter(History.user_id == user_id, Food.status == 1)
            .order_by(History.viewed_at.desc())
            .limit(limit)
            .all()
        )

    def clear(self, user_id):
        """清空某用户的全部浏览记录。"""
        self.session.query(History).filter(History.user_id == user_id).delete()
        self.session.commit()
