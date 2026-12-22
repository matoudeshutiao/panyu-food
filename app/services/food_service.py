# -*- coding: utf-8 -*-
"""美食模块业务逻辑层。

职责：参数校验、调用数据访问层、组装返回数据。
不直接访问数据库，便于替换实现和单独测试。
"""

MAX_PAGE_SIZE = 50


class FoodService:
    """美食查询服务。"""

    def __init__(self, food_repo, rating_repo):
        # 依赖注入：两个仓库分别来自美食模块与评分模块
        self.food_repo = food_repo
        self.rating_repo = rating_repo

    def list_foods(
        self,
        page=1,
        size=10,
        category_id=None,
        tag=None,
        keyword=None,
        price_min=None,
        price_max=None,
        sort=None,
    ):
        """分页查询美食列表。"""
        page = max(1, int(page))
        size = min(max(1, int(size)), MAX_PAGE_SIZE)
        # 关键词首尾空格不影响匹配；只有空白时视为未输入
        keyword = (keyword or "").strip() or None

        items, total = self.food_repo.find_by_conditions(
            page=page,
            size=size,
            category_id=category_id,
            tag=tag,
            keyword=keyword,
            price_min=price_min,
            price_max=price_max,
            sort=sort,
        )

        # 批量取平均分，避免逐条查询
        score_map = self.rating_repo.avg_scores_for([f.food_id for f in items])

        return {
            "page": page,
            "size": size,
            "total": total,
            "list": [
                self._to_summary(food, score_map.get(food.food_id, 0.0))
                for food in items
            ],
        }

    def get_detail(self, food_id):
        """查询美食详情，下架或不存在时返回 None。"""
        food = self.food_repo.find_by_id(food_id)
        if food is None or food.status != 1:
            return None

        summary = self._to_summary(food, self.rating_repo.avg_score(food.food_id))
        summary.update(
            {
                "category": food.category.name if food.category else None,
                "business_hours": food.business_hours,
                "taste": food.taste,
                "location": food.location,
                "image_url": food.image_url,
                "description": food.description,
                "rating_count": self.rating_repo.count_by_food(food.food_id),
            }
        )
        return summary

    def list_related(self, food_id, limit=4):
        """相关推荐：同分类、共同标签越多越靠前，最多 limit 条。"""
        food = self.food_repo.find_by_id(food_id)
        if food is None or food.status != 1:
            return []

        candidates, _ = self.food_repo.find_by_conditions(page=1, size=50)
        candidates = [item for item in candidates if item.food_id != food.food_id]
        score_map = self.rating_repo.avg_scores_for(
            [item.food_id for item in candidates]
        )
        tag_names = {tag.name for tag in food.tags}

        def rank(item):
            shared = len(tag_names & {tag.name for tag in item.tags})
            same_category = 1 if item.category_id == food.category_id else 0
            avg = score_map.get(item.food_id, 0.0)
            return (same_category * 2 + shared, avg, -item.food_id)

        candidates.sort(key=rank, reverse=True)
        return [
            self._to_summary(item, score_map.get(item.food_id, 0.0))
            for item in candidates[:limit]
        ]

    def list_same_merchant(self, food_id, limit=4):
        """同商家其他菜品：按位置里的商家名匹配，平均分高的在前。"""
        food = self.food_repo.find_by_id(food_id)
        if food is None or food.status != 1 or not food.location:
            return []

        merchant = food.location.split("·")[-1].strip()
        candidates = [
            item
            for item in self.food_repo.find_all_admin()
            if item.status == 1
            and item.food_id != food.food_id
            and item.location
            and item.location.split("·")[-1].strip() == merchant
        ]
        score_map = self.rating_repo.avg_scores_for(
            [item.food_id for item in candidates]
        )
        candidates.sort(
            key=lambda item: (-score_map.get(item.food_id, 0.0), item.food_id)
        )
        return [
            self._to_summary(item, score_map.get(item.food_id, 0.0))
            for item in candidates[:limit]
        ]

    def list_categories(self):
        """返回全部分类。"""
        return [
            {"category_id": c.category_id, "name": c.name}
            for c in self.food_repo.find_all_categories()
        ]

    def list_tags(self):
        """返回全部健康标签。"""
        return [
            {"tag_id": t.tag_id, "name": t.name, "type": t.type}
            for t in self.food_repo.find_all_tags()
        ]

    @staticmethod
    def _to_summary(food, avg_rating):
        """把实体转换为列表/详情共用的摘要字典。"""
        return {
            "food_id": food.food_id,
            "name": food.name,
            "category_id": food.category_id,
            "price_min": float(food.price_min),
            "price_max": float(food.price_max),
            "distance": float(food.distance) if food.distance is not None else None,
            "tags": [tag.name for tag in food.tags],
            "avg_rating": avg_rating,
        }
