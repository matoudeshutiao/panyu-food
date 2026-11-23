"""用内存数据库验证推荐服务的筛选和返回值。"""

import unittest
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models import Base, Category, Food, Rating, Tag
from app.repositories.food_repository import FoodRepository
from app.repositories.rating_repository import RatingRepository
from app.services.recommend_service import RecommendService


class RecommendServiceTest(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.session = Session(engine)
        self.addCleanup(self.session.close)
        category = Category(name="面食")
        light = Tag(name="清淡", type="口味")
        self.session.add_all([category, light])
        self.session.flush()
        self.category = category.category_id
        self.noodles = self.add_food("牛肉粿条", tags=[light])
        self.add_food("已下架面食", status=0, tags=[light])
        self.rice = self.add_food("盖浇饭")
        self.session.add_all(
            [
                Rating(user_id=1, food_id=self.noodles.food_id, score=5),
                Rating(user_id=2, food_id=self.noodles.food_id, score=4),
            ]
        )
        self.session.flush()
        self.service = RecommendService(
            FoodRepository(self.session), RatingRepository(self.session)
        )

    def add_food(self, name, **fields):
        food = Food(
            name=name,
            category_id=self.category,
            price_min=15,
            price_max=25,
            **fields,
        )
        self.session.add(food)
        self.session.flush()
        return food

    def test_random_returns_one(self):
        """按任意候选位置抽取时，返回对应的一条上架美食。"""
        with patch("app.services.recommend_service.random.randint", return_value=2) as draw:
            result = self.service.random_one()
        draw.assert_called_once_with(1, 2)
        self.assertEqual(result["food"]["food_id"], self.rice.food_id)
        self.assertIsNone(result["food"]["distance"])
        self.assertEqual(result["food"]["avg_rating"], 0.0)
        self.assertEqual(result["reason"], "随机为你挑选")

    def test_random_filter_by_tag(self):
        """筛选标签并使用已有评分统计，返回完整的美食摘要。"""
        result = self.service.random_one(tag="清淡")
        self.assertEqual(
            result["food"],
            {
                "food_id": self.noodles.food_id,
                "name": "牛肉粿条",
                "category_id": self.category,
                "price_min": 15.0,
                "price_max": 25.0,
                "distance": None,
                "tags": ["清淡"],
                "avg_rating": 4.5,
            },
        )
        self.assertIn("清淡", result["reason"])
        self.assertIn("评分较高", result["reason"])

    def test_random_empty_returns_none(self):
        """未匹配标签时不退回到全量推荐。"""
        self.assertIsNone(self.service.random_one(tag="不存在"))

    def test_random_excludes_offline(self):
        """即使存在同标签下架菜品，该标签无上架候选时也返回空。"""
        self.noodles.status = 0
        self.assertIsNone(self.service.random_one(tag="清淡"))
