# -*- coding: utf-8 -*-
"""数据访问层导出。"""
from app.repositories.base_repository import BaseRepository
from app.repositories.food_repository import FoodRepository
from app.repositories.rating_repository import RatingRepository
from app.repositories.user_repository import UserRepository

__all__ = ["BaseRepository", "FoodRepository", "RatingRepository", "UserRepository"]
