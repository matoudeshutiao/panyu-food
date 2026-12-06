# -*- coding: utf-8 -*-
"""个性化推荐测试：行为权重、排序、排除已评分、下架过滤。"""
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import Base, Category, Favorite, Food, History, Rating, Tag
from app.repositories.favorite_repository import FavoriteRepository
from app.repositories.food_repository import FoodRepository
from app.repositories.history_repository import HistoryRepository
from app.repositories.rating_repository import RatingRepository
from app.services.personalized_service import PersonalizedService


class PersonalizedServiceTest(unittest.TestCase):
    """使用内存 SQLite，不依赖 Flask。"""

    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine)()

        category = Category(name="面食")
        light = Tag(name="清淡", type="口味")
        spicy = Tag(name="重口", type="口味")
        self.session.add_all([category, light, spicy])
        self.session.flush()

        def add_food(name, price, tags, status=1):
            food = Food(
                name=name,
                category_id=category.category_id,
                price_min=price,
                price_max=price + 5,
                status=status,
            )
            food.tags = tags
            self.session.add(food)
            self.session.flush()
            return food

        self.noodles = add_food("牛肉粿条", 15, [light])
        self.ramen = add_food("兰州拉面", 15, [light])
        self.xiaomian = add_food("重庆小面", 12, [spicy])
        self.pancake = add_food("手抓饼", 6, [spicy])
        self.offline = add_food("下架面食", 10, [light], status=0)

        # 其他用户的评分构成平均分：粿条 3.0，拉面 5.0，小面 5.0，手抓饼 4.0
        for food, score in (
            (self.noodles, 3),
            (self.ramen, 5),
            (self.xiaomian, 5),
            (self.pancake, 4),
        ):
            self.session.add(Rating(user_id=99, food_id=food.food_id, score=score))
        self.session.commit()

        self.service = PersonalizedService(
            FoodRepository(self.session),
            RatingRepository(self.session),
            FavoriteRepository(self.session),
            HistoryRepository(self.session),
        )

    def tearDown(self):
        self.session.close()
        Base.metadata.drop_all(self.engine)

    def test_no_behavior_returns_empty(self):
        self.assertEqual(self.service.recommend(1), [])

    def test_favorite_drives_tag_preference(self):
        self.session.add(Favorite(user_id=1, food_id=self.noodles.food_id))
        self.session.commit()

        result = self.service.recommend(1)
        self.assertEqual(result[0]["name"], "兰州拉面")
        self.assertIn("清淡", result[0]["reason"])

    def test_high_rating_drives_preference_and_excludes_rated(self):
        self.session.add(Rating(user_id=1, food_id=self.xiaomian.food_id, score=5))
        self.session.commit()

        names = [item["name"] for item in self.service.recommend(1)]
        self.assertEqual(names[0], "手抓饼")
        self.assertNotIn("重庆小面", names)

    def test_low_rating_penalizes_tag(self):
        self.session.add(Rating(user_id=1, food_id=self.xiaomian.food_id, score=1))
        self.session.commit()

        names = [item["name"] for item in self.service.recommend(1)]
        self.assertEqual(names[-1], "手抓饼")

    def test_history_contributes(self):
        self.session.add(History(user_id=1, food_id=self.ramen.food_id))
        self.session.commit()

        result = self.service.recommend(1)
        self.assertEqual(result[0]["name"], "兰州拉面")

    def test_limit_and_offline_filter(self):
        self.session.add(Favorite(user_id=1, food_id=self.noodles.food_id))
        self.session.commit()

        result = self.service.recommend(1, limit=2)
        self.assertEqual(len(result), 2)
        self.assertNotIn("下架面食", [item["name"] for item in result])


if __name__ == "__main__":
    unittest.main()
