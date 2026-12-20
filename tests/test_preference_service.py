# -*- coding: utf-8 -*-
"""偏好业务测试：读写、校验、推荐过滤。"""
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import Base, Category, Food, History, Rating, Tag, UserPreference
from app.repositories.favorite_repository import FavoriteRepository
from app.repositories.food_repository import FoodRepository
from app.repositories.history_repository import HistoryRepository
from app.repositories.preference_repository import PreferenceRepository
from app.repositories.rating_repository import RatingRepository
from app.services.personalized_service import PersonalizedService
from app.services.preference_service import PreferenceError, PreferenceService, is_blocked
from app.services.recommend_service import RecommendService


class PreferenceServiceTest(unittest.TestCase):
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
        vegan_tag = Tag(name="可素", type="饮食")
        spicy = Tag(name="重口", type="口味")
        light = Tag(name="清淡", type="口味")
        self.session.add_all([category, vegan_tag, spicy, light])
        self.session.flush()

        def add_food(name, tags):
            food = Food(
                name=name,
                category_id=category.category_id,
                price_min=10,
                price_max=20,
                status=1,
            )
            food.tags = tags
            self.session.add(food)
            self.session.flush()
            return food

        self.veg = add_food("素面", [vegan_tag])
        self.meat = add_food("辣子鸡", [spicy])
        self.noodle = add_food("清汤面", [light])
        self.session.add_all([
            Rating(user_id=99, food_id=self.veg.food_id, score=5),
            Rating(user_id=99, food_id=self.meat.food_id, score=5),
            Rating(user_id=99, food_id=self.noodle.food_id, score=3),
        ])
        self.session.commit()

        self.food_repo = FoodRepository(self.session)
        self.service = PreferenceService(
            PreferenceRepository(self.session), self.food_repo
        )

    def tearDown(self):
        self.session.close()
        Base.metadata.drop_all(self.engine)

    def test_default_preferences(self):
        self.assertEqual(
            self.service.get(1), {"vegan": False, "avoid_tags": [], "like_tags": []}
        )

    def test_update_and_persist(self):
        data = self.service.update(1, True, ["重口", " 重口 ", ""], ["清淡", "清淡"])
        self.assertTrue(data["vegan"])
        self.assertEqual(data["avoid_tags"], ["重口"])
        self.assertEqual(data["like_tags"], ["清淡"])
        self.assertEqual(self.service.get(1), data)
        self.assertIsNotNone(self.session.get(UserPreference, 1))

    def test_unknown_tag_rejected(self):
        with self.assertRaises(PreferenceError) as ctx:
            self.service.update(1, False, ["不存在的标签"])
        self.assertEqual(ctx.exception.code, 4002)
        with self.assertRaises(PreferenceError) as ctx:
            self.service.update(1, False, [], ["也不存在"])
        self.assertEqual(ctx.exception.code, 4002)

    def test_is_blocked_rules(self):
        prefs = {"vegan": True, "avoid_tags": ["重口"]}
        self.assertFalse(is_blocked(self.veg, prefs))
        self.assertTrue(is_blocked(self.meat, prefs))
        self.assertTrue(is_blocked(self.noodle, prefs))  # 素食要求「可素」
        self.assertEqual(
            is_blocked(self.noodle, {"vegan": False, "avoid_tags": []}), False
        )

    def test_random_recommend_filters(self):
        service = RecommendService(self.food_repo, RatingRepository(self.session))
        for _ in range(5):
            result = service.random_one(exclude_tags=["重口", "清淡"], require_tags=["可素"])
            self.assertEqual(result["food"]["name"], "素面")

    def test_random_recommend_no_candidate(self):
        service = RecommendService(self.food_repo, RatingRepository(self.session))
        self.assertIsNone(service.random_one(exclude_tags=["可素", "重口", "清淡"]))

    def test_personalized_respects_preferences(self):
        self.session.add(History(user_id=1, food_id=self.meat.food_id))
        self.session.add(UserPreference(user_id=1, vegan=1, avoid_tags=None))
        self.session.commit()

        service = PersonalizedService(
            self.food_repo,
            RatingRepository(self.session),
            FavoriteRepository(self.session),
            HistoryRepository(self.session),
            PreferenceRepository(self.session),
        )
        names = [item["name"] for item in service.recommend(1)]
        self.assertEqual(names, ["素面"])

    def test_personalized_uses_like_tags_alone(self):
        """只设置了「喜欢」标签、没有任何行为，也能推荐并优先展示匹配菜品。"""
        self.session.add(UserPreference(user_id=1, like_tags="清淡"))
        self.session.commit()

        service = PersonalizedService(
            self.food_repo,
            RatingRepository(self.session),
            FavoriteRepository(self.session),
            HistoryRepository(self.session),
            PreferenceRepository(self.session),
        )
        result = service.recommend(1)
        self.assertTrue(result)
        self.assertEqual(result[0]["name"], "清汤面")
        self.assertIn("清淡", result[0]["reason"])


if __name__ == "__main__":
    unittest.main()
