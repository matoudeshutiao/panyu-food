# -*- coding: utf-8 -*-
"""浏览历史业务逻辑：记录浏览、查询最近浏览、清空历史。"""
from datetime import datetime

from app.models import History
from app.services.food_service import FoodService


class HistoryError(Exception):
    """浏览历史业务异常，携带对外错误码。"""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class HistoryService:
    """浏览历史服务。"""

    def __init__(self, food_repo, rating_repo, history_repo):
        self.food_repo = food_repo
        self.rating_repo = rating_repo
        self.history_repo = history_repo

    def record(self, user_id, food_id):
        """记录一次浏览；同一菜品重复浏览只更新时间。"""
        food = self.food_repo.find_by_id(food_id)
        if food is None or food.status != 1:
            raise HistoryError(4004, "美食不存在或已下架")

        history = self.history_repo.find_by_user_and_food(user_id, food_id)
        if history is None:
            history = History(user_id=user_id, food_id=food_id)
            self.history_repo.save(history)
        else:
            history.viewed_at = datetime.now()
            self.history_repo.save(history)

        return {
            "food_id": food_id,
            "viewed_at": history.viewed_at.strftime("%Y-%m-%d %H:%M:%S"),
        }

    def list_history(self, user_id, limit=20):
        """最近的浏览记录，附带美食摘要与浏览时间。"""
        rows = self.history_repo.list_recent(user_id, limit)
        score_map = self.rating_repo.avg_scores_for([food.food_id for food, _ in rows])
        result = []
        for food, viewed_at in rows:
            item = FoodService._to_summary(food, score_map.get(food.food_id, 0.0))
            item["viewed_at"] = viewed_at.strftime("%Y-%m-%d %H:%M") if viewed_at else None
            result.append(item)
        return result

    def clear(self, user_id):
        """清空当前用户的浏览记录。"""
        self.history_repo.clear(user_id)
