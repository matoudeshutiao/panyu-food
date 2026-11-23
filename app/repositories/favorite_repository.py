# -*- coding: utf-8 -*-
"""收藏数据访问层。"""
from app.models import Favorite, Food
from app.repositories.base_repository import BaseRepository


class FavoriteRepository(BaseRepository):
    """用户收藏的增删查。"""

    def find_by_id(self, entity_id):
        return self.session.get(Favorite, entity_id)

    def find_by_user_and_food(self, user_id, food_id):
        """查收藏记录，没有则返回 None。"""
        return (
            self.session.query(Favorite)
            .filter(Favorite.user_id == user_id, Favorite.food_id == food_id)
            .first()
        )

    def list_foods(self, user_id):
        """用户收藏的上架美食，最近收藏的在前。"""
        return (
            self.session.query(Food)
            .join(Favorite, Favorite.food_id == Food.food_id)
            .filter(Favorite.user_id == user_id, Food.status == 1)
            .order_by(Favorite.favorite_id.desc())
            .all()
        )
