# -*- coding: utf-8 -*-
"""实体模型导出。"""
from app.models.base import Base
from app.models.comment import Comment
from app.models.favorite import Favorite
from app.models.food import Category, Food, Tag, food_tag
from app.models.history import History
from app.models.preference import UserPreference
from app.models.rating import Rating
from app.models.user import User

__all__ = [
    "Base",
    "Category",
    "Tag",
    "Food",
    "food_tag",
    "Rating",
    "Comment",
    "Favorite",
    "History",
    "UserPreference",
    "User",
]
