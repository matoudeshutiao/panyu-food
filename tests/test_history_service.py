# -*- coding: utf-8 -*-
"""浏览历史业务逻辑测试：记录、更新、排序、过滤、清空。"""
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import Base, Category, Food, History, Rating
from app.repositories.food_repository import FoodRepository
from app.repositories.history_repository import HistoryRepository
from app.repositories.rating_repository import RatingRepository
from app.services.history_service import HistoryError, HistoryService


class HistoryServiceTest(unittest.TestCase):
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
        self.noodles = Food(
            name="牛肉粿条",
            category_id=category.category_id,
            price_min=15,
            price_max=25,
            status=1,
        )
        self.rice = Food(
            name="盖浇饭",
            category_id=category.category_id,
            price_min=18,
            price_max=25,
            status=1,
        )
        self.offline = Food(
            name="下架面食",
            category_id=category.category_id,
            price_min=10,
            price_max=15,
            status=0,
        )
        self.session.add_all([self.noodles, self.rice, self.offline])
        self.session.flush()
        self.session.add(Rating(user_id=1, food_id=self.noodles.food_id, score=4))
        self.session.commit()

        self.service = HistoryService(
            FoodRepository(self.session),
            RatingRepository(self.session),
            HistoryRepository(self.session),
        )

    def tearDown(self):
        self.session.close()
        Base.metadata.drop_all(self.engine)

    def test_record_success(self):
        data = self.service.record(1, self.noodles.food_id)
        self.assertEqual(data["food_id"], self.noodles.food_id)
        self.assertTrue(data["viewed_at"])

    def test_record_twice_keeps_single_row(self):
        self.service.record(1, self.noodles.food_id)
        self.service.record(1, self.noodles.food_id)
        self.assertEqual(self.session.query(History).count(), 1)

    def test_record_offline_food(self):
        with self.assertRaises(HistoryError) as ctx:
            self.service.record(1, self.offline.food_id)
        self.assertEqual(ctx.exception.code, 4004)

    def test_list_history_order_and_summary(self):
        self.service.record(1, self.noodles.food_id)
        self.service.record(1, self.rice.food_id)
        items = self.service.list_history(1)
        self.assertEqual([item["name"] for item in items], ["盖浇饭", "牛肉粿条"])
        self.assertEqual(items[1]["avg_rating"], 4.0)
        self.assertIn("viewed_at", items[0])

    def test_list_excludes_offline(self):
        self.session.add(History(user_id=1, food_id=self.offline.food_id))
        self.session.commit()
        self.assertEqual(self.service.list_history(1), [])

    def test_clear(self):
        self.service.record(1, self.noodles.food_id)
        self.service.clear(1)
        self.assertEqual(self.service.list_history(1), [])


if __name__ == "__main__":
    unittest.main()
