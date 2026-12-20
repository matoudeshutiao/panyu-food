# -*- coding: utf-8 -*-
"""个性化推荐：根据收藏、评分与浏览历史提取标签偏好并排序。"""
from app.services.food_service import FoodService
from app.services.preference_service import is_blocked

FAVORITE_WEIGHT = 2
HISTORY_WEIGHT = 1
LIKE_WEIGHT = 3
RATING_WEIGHT_FACTOR = 1
AVG_RATING_BOOST = 0.5
MAX_HISTORY = 50


class PersonalizedService:
    """基于用户行为的推荐服务。"""

    def __init__(
        self, food_repo, rating_repo, favorite_repo, history_repo, preference_repo=None
    ):
        self.food_repo = food_repo
        self.rating_repo = rating_repo
        self.favorite_repo = favorite_repo
        self.history_repo = history_repo
        self.preference_repo = preference_repo

    def recommend(self, user_id, limit=6):
        """返回最多 limit 条个性化推荐；没有任何行为时返回空列表。"""
        tag_weights = {}
        prefs = self._preferences(user_id)
        rating_rows = self.rating_repo.list_by_user(user_id)
        rated_ids = {rating.food_id for rating in rating_rows}
        has_behavior = bool(rating_rows)

        # 1. 评分：高于 3 分正向加权，低于 3 分负向，3 分不计
        for rating in rating_rows:
            food = self.food_repo.find_by_id(rating.food_id)
            if food is None:
                continue
            weight = (rating.score - 3) * RATING_WEIGHT_FACTOR
            if weight:
                self._add_tags(tag_weights, food, weight)

        # 2. 收藏：每个标签 +2
        favorites = self.favorite_repo.list_foods(user_id)
        if favorites:
            has_behavior = True
        for food in favorites:
            self._add_tags(tag_weights, food, FAVORITE_WEIGHT)

        # 3. 浏览历史：每个标签 +1
        history = self.history_repo.list_recent(user_id, MAX_HISTORY)
        if history:
            has_behavior = True
        for food, _ in history:
            self._add_tags(tag_weights, food, HISTORY_WEIGHT)

        # 4. 偏好设置里"喜欢的标签"：每个 +3，本身也算作推荐依据
        if prefs["like_tags"]:
            has_behavior = True
            for name in prefs["like_tags"]:
                tag_weights[name] = tag_weights.get(name, 0) + LIKE_WEIGHT

        if not has_behavior:
            return []

        # 5. 候选集：全部上架菜品，排除用户已评分的，并按饮食偏好过滤
        foods = [food for food in self.food_repo.find_all_admin() if food.status == 1]
        score_map = self.rating_repo.avg_scores_for([food.food_id for food in foods])

        scored = []
        for food in foods:
            if food.food_id in rated_ids:
                continue
            if is_blocked(food, prefs):
                continue
            matched = [
                tag.name for tag in food.tags if tag_weights.get(tag.name, 0) > 0
            ]
            base = sum(tag_weights.get(tag.name, 0) for tag in food.tags)
            avg = score_map.get(food.food_id, 0.0)
            scored.append((base + avg * AVG_RATING_BOOST, avg, matched, food))

        scored.sort(key=lambda item: (-item[0], -item[1], item[3].food_id))

        result = []
        for score, avg, matched, food in scored[:limit]:
            summary = FoodService._to_summary(food, avg)
            summary["matched_tags"] = matched[:2]
            summary["reason"] = self._reason(matched, avg)
            result.append(summary)
        return result

    def _preferences(self, user_id):
        """读取用户偏好；未注入仓库时返回空偏好。"""
        empty = {"vegan": False, "avoid_tags": [], "like_tags": []}
        if self.preference_repo is None:
            return empty
        row = self.preference_repo.find_by_user_id(user_id)
        if row is None:
            return empty
        return {
            "vegan": bool(row.vegan),
            "avoid_tags": [name for name in (row.avoid_tags or "").split(";") if name],
            "like_tags": [name for name in (row.like_tags or "").split(";") if name],
        }

    @staticmethod
    def _add_tags(tag_weights, food, weight):
        for tag in food.tags:
            tag_weights[tag.name] = tag_weights.get(tag.name, 0) + weight

    @staticmethod
    def _reason(matched, avg):
        """生成一句简短的推荐理由。"""
        if matched:
            return "根据你喜欢的「{}」推荐".format("」「".join(matched[:2]))
        if avg >= 4:
            return "评分较高"
        return "为你挑选"
