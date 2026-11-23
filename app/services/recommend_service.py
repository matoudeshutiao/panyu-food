"""一键推荐：从符合条件的上架美食中随机挑选一条。"""

import random


HIGH_RATING = 4.0


class RecommendService:
    """复用美食查询和评分统计，生成推荐结果。"""

    def __init__(self, food_repo, rating_repo):
        self.food_repo = food_repo
        self.rating_repo = rating_repo

    def random_one(self, tag=None):
        """按可选标签随机选一条美食，无候选时返回 None。"""
        foods, total = self.food_repo.find_by_conditions(page=1, size=1, tag=tag)
        if not foods:
            return None

        # 每页一条，随机页码覆盖所有符合条件的美食。
        page = random.randint(1, total)
        if page != 1:
            foods, _ = self.food_repo.find_by_conditions(page=page, size=1, tag=tag)
            if not foods:
                return None

        food = foods[0]
        avg_rating = self.rating_repo.avg_score(food.food_id)
        reason = []
        if tag:
            reason.append(f"符合你的「{tag}」偏好")
        if avg_rating >= HIGH_RATING:
            reason.append("评分较高")

        return {
            "food": {
                "food_id": food.food_id,
                "name": food.name,
                "category_id": food.category_id,
                "price_min": float(food.price_min),
                "price_max": float(food.price_max),
                "distance": float(food.distance) if food.distance is not None else None,
                "tags": [label.name for label in food.tags],
                "avg_rating": avg_rating,
            },
            "reason": "，".join(reason) or "随机为你挑选",
        }
