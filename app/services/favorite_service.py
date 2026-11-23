# -*- coding: utf-8 -*-
"""收藏模块业务逻辑：收藏、取消收藏、我的收藏列表。"""
from app.models import Favorite
from app.services.food_service import FoodService


class FavoriteError(Exception):
    """收藏业务异常，携带对外错误码。"""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class FavoriteService:
    """收藏服务。"""

    def __init__(self, food_repo, rating_repo, favorite_repo):
        self.food_repo = food_repo
        self.rating_repo = rating_repo
        self.favorite_repo = favorite_repo

    def add(self, user_id, food_id):
        """收藏美食，重复收藏视为成功（幂等）。"""
        food = self.food_repo.find_by_id(food_id)
        if food is None or food.status != 1:
            raise FavoriteError(3002, "美食不存在或已下架")

        if self.favorite_repo.find_by_user_and_food(user_id, food_id) is None:
            self.favorite_repo.save(Favorite(user_id=user_id, food_id=food_id))
        return {"food_id": food_id, "favorite": True}

    def remove(self, user_id, food_id):
        """取消收藏。"""
        favorite = self.favorite_repo.find_by_user_and_food(user_id, food_id)
        if favorite is None:
            raise FavoriteError(3003, "尚未收藏该美食")
        self.favorite_repo.delete(favorite)
        return {"food_id": food_id, "favorite": False}

    def is_favorite(self, user_id, food_id):
        """是否已收藏。"""
        return (
            self.favorite_repo.find_by_user_and_food(user_id, food_id) is not None
        )

    def list_favorites(self, user_id):
        """我的收藏：复用美食摘要格式，批量取平均分。"""
        foods = self.favorite_repo.list_foods(user_id)
        score_map = self.rating_repo.avg_scores_for([f.food_id for f in foods])
        return [
            FoodService._to_summary(food, score_map.get(food.food_id, 0.0))
            for food in foods
        ]
