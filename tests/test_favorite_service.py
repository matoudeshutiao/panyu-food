# -*- coding: utf-8 -*-
"""收藏业务逻辑测试：收藏、重复收藏、取消、列表。"""
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import Base, Category, Favorite, Food, Rating
from app.repositories.favorite_repository import FavoriteRepository
from app.repositories.food_repository import FoodRepository
from app.repositories.rating_repository import RatingRepository
from app.services.favorite_service import FavoriteError, FavoriteService


class FavoriteServiceTest(unittest.TestCase):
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
        self.session.add(category)
        self.session.flush()

        self.food = Food(
            name="牛肉粿条",
            category_id=category.category_id,
            price_min=15,
            price_max=25,
            distance=300,
            status=1,
        )
        self.offline = Food(
            name="下架面食",
            category_id=category.category_id,
            price_min=10,
            price_max=15,
            status=0,
        )
        self.session.add_all([self.food, self.offline])
        self.session.flush()
        self.session.add(Rating(user_id=1, food_id=self.food.food_id, score=5))
        self.session.add(Rating(user_id=2, food_id=self.food.food_id, score=4))
        self.session.commit()

        self.service = FavoriteService(
            FoodRepository(self.session),
            RatingRepository(self.session),
            FavoriteRepository(self.session),
        )

    def tearDown(self):
        self.session.close()
        Base.metadata.drop_all(self.engine)

    def test_add_and_is_favorite(self):
        result = self.service.add(1, self.food.food_id)
        self.assertTrue(result["favorite"])
        self.assertTrue(self.service.is_favorite(1, self.food.food_id))

    def test_add_twice_is_idempotent(self):
        self.service.add(1, self.food.food_id)
        self.service.add(1, self.food.food_id)
        self.assertEqual(self.session.query(Favorite).count(), 1)

    def test_remove(self):
        self.service.add(1, self.food.food_id)
        result = self.service.remove(1, self.food.food_id)
        self.assertFalse(result["favorite"])
        self.assertFalse(self.service.is_favorite(1, self.food.food_id))

    def test_remove_missing_raises(self):
        with self.assertRaises(FavoriteError) as ctx:
            self.service.remove(1, self.food.food_id)
        self.assertEqual(ctx.exception.code, 3003)

    def test_add_offline_food_raises(self):
        with self.assertRaises(FavoriteError) as ctx:
            self.service.add(1, self.offline.food_id)
        self.assertEqual(ctx.exception.code, 3002)

    def test_list_favorites_with_avg_rating(self):
        self.service.add(1, self.food.food_id)
        foods = self.service.list_favorites(1)
        self.assertEqual(len(foods), 1)
        self.assertEqual(foods[0]["name"], "牛肉粿条")
        self.assertEqual(foods[0]["avg_rating"], 4.5)

    def test_list_excludes_offline(self):
        self.service.add(1, self.food.food_id)
        # 直接写入一条下架菜品的收藏，列表中应当被过滤
        self.session.add(Favorite(user_id=1, food_id=self.offline.food_id))
        self.session.commit()
        foods = self.service.list_favorites(1)
        names = [f["name"] for f in foods]
        self.assertNotIn("下架面食", names)


if __name__ == "__main__":
    unittest.main()
