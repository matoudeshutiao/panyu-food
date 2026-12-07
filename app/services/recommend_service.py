"""一键推荐：从符合条件的上架美食中随机挑选一条。"""

import random


HIGH_RATING = 4.0


class RecommendService:
    """复用美食查询和评分统计，生成推荐结果。"""

    def __init__(self, food_repo, rating_repo):
        self.food_repo = food_repo
        self.rating_repo = rating_repo

    def random_one(self, tag=None, exclude_tags=None, require_tags=None):
        """按可选标签随机选一条美食，无候选时返回 None。

        exclude_tags / require_tags 用于饮食偏好过滤：前者排除含这些标签的菜品，
        后者要求菜品同时具备这些标签（例如素食要求「可素」）。
        """
        exclude = set(exclude_tags or [])
        require = set(require_tags or [])

        if exclude or require:
            foods, _ = self.food_repo.find_by_conditions(page=1, size=10000, tag=tag)
            allowed = []
            for food in foods:
                names = {label.name for label in food.tags}
                if names & exclude:
                    continue
                if not require.issubset(names):
                    continue
                allowed.append(food)
            if not allowed:
                return None
            return self._build_result(random.choice(allowed), tag)

        foods, total = self.food_repo.find_by_conditions(page=1, size=1, tag=tag)
        if not foods:
            return None

        # 每页一条，随机页码覆盖所有符合条件的美食。
        page = random.randint(1, total)
        if page != 1:
            foods, _ = self.food_repo.find_by_conditions(page=page, size=1, tag=tag)
            if not foods:
                return None

        return self._build_result(foods[0], tag)

    def _build_result(self, food, tag):
        """把美食实体组装成推荐结果。"""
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
