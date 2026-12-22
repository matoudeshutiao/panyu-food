# -*- coding: utf-8 -*-
"""美食模块单元测试。

不依赖 Flask 与真实数据库，使用内存 SQLite，可单独运行：
    python -m unittest discover -s tests -v
"""
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import Base, Category, Food, Rating, Tag
from app.repositories.food_repository import FoodRepository
from app.repositories.rating_repository import RatingRepository
from app.services.food_service import FoodService


class FoodServiceTest(unittest.TestCase):
    """FoodService 的单元测试。"""

    def setUp(self):
        # 内存数据库 + StaticPool：保证所有连接共享同一份数据
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine)()
        self._seed()

        self.service = FoodService(
            FoodRepository(self.session), RatingRepository(self.session)
        )

    def tearDown(self):
        self.session.rollback()
        self.session.close()
        Base.metadata.drop_all(self.engine)

    def _seed(self):
        """写入测试数据：3 个分类、3 个标签、4 条美食、若干评分。"""
        noodle = Category(name="面食")
        rice = Category(name="米饭快餐")
        drink = Category(name="饮品")

        light = Tag(name="清淡", type="口味")
        spicy = Tag(name="重口", type="口味")
        low_cal = Tag(name="低卡", type="热量")

        self.session.add_all([noodle, rice, drink, light, spicy, low_cal])
        self.session.flush()

        foods = [
            Food(name="牛肉粿条", category_id=noodle.category_id,
                 price_min=15, price_max=25, distance=350, status=1, tags=[light]),
            Food(name="重庆小面", category_id=noodle.category_id,
                 price_min=12, price_max=20, distance=1200, status=1, tags=[spicy]),
            Food(name="黄焖鸡米饭", category_id=rice.category_id,
                 price_min=18, price_max=28, distance=1100, status=1, tags=[spicy]),
            Food(name="柠檬茶", category_id=drink.category_id,
                 price_min=8, price_max=15, distance=200, status=1, tags=[low_cal]),
            Food(name="已下架小吃", category_id=rice.category_id,
                 price_min=5, price_max=9, distance=100, status=0, tags=[]),
        ]
        self.session.add_all(foods)
        self.session.flush()

        # 牛肉粿条：5、4 分 → 平均 4.5；重庆小面：4 分 → 4.0
        self.session.add_all([
            Rating(user_id=1, food_id=foods[0].food_id, score=5),
            Rating(user_id=2, food_id=foods[0].food_id, score=4),
            Rating(user_id=1, food_id=foods[1].food_id, score=4),
        ])
        self.session.commit()
        self.food_ids = [f.food_id for f in foods]

    def test_list_foods_excludes_offline(self):
        """列表默认只返回上架美食。"""
        result = self.service.list_foods()
        self.assertEqual(result["total"], 4)
        names = [item["name"] for item in result["list"]]
        self.assertNotIn("已下架小吃", names)

    def test_list_foods_pagination(self):
        """分页参数生效，返回总数与当前页。"""
        result = self.service.list_foods(page=2, size=2)
        self.assertEqual(result["page"], 2)
        self.assertEqual(result["size"], 2)
        self.assertEqual(result["total"], 4)
        self.assertEqual(len(result["list"]), 2)

    def test_page_size_is_capped(self):
        """单页数量不能超过上限 50。"""
        result = self.service.list_foods(page=1, size=999)
        self.assertEqual(result["size"], 50)

    def test_filter_by_category(self):
        """按分类筛选。"""
        result = self.service.list_foods(category_id=1)
        self.assertEqual(result["total"], 2)
        self.assertTrue(all(item["category_id"] == 1 for item in result["list"]))

    def test_filter_by_keyword(self):
        """按名称关键词模糊搜索。"""
        result = self.service.list_foods(keyword="粿条")
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["list"][0]["name"], "牛肉粿条")

    def test_keyword_is_trimmed(self):
        """关键词首尾空格应被忽略（TDD：先写的失败用例）。"""
        result = self.service.list_foods(keyword="  粿条  ")
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["list"][0]["name"], "牛肉粿条")

    def test_filter_by_price_range(self):
        """价格区间按“有交集”匹配。"""
        result = self.service.list_foods(price_min=20, price_max=25)
        names = {item["name"] for item in result["list"]}
        self.assertIn("牛肉粿条", names)      # 15-25 与 20-25 有交集
        self.assertIn("黄焖鸡米饭", names)    # 18-28 与 20-25 有交集
        self.assertNotIn("柠檬茶", names)     # 8-15 无交集

    def test_filter_by_tag(self):
        """按健康标签筛选。"""
        result = self.service.list_foods(tag="重口")
        names = {item["name"] for item in result["list"]}
        self.assertEqual(names, {"重庆小面", "黄焖鸡米饭"})

    def test_sort_by_price_asc(self):
        """按最低价升序排序。"""
        result = self.service.list_foods(sort="price_asc")
        prices = [item["price_min"] for item in result["list"]]
        self.assertEqual(prices, sorted(prices))

    def test_sort_by_rating_desc(self):
        """按平均分从高到低排序，无评分的排最后。"""
        result = self.service.list_foods(sort="rating_desc")
        names = [item["name"] for item in result["list"]]
        self.assertEqual(names[0], "牛肉粿条")   # 4.5
        self.assertEqual(names[1], "重庆小面")   # 4.0
        self.assertIn(names[-1], ("黄焖鸡米饭", "柠檬茶"))

    def test_avg_rating_in_list(self):
        """列表返回的平均分由评分模块提供。"""
        result = self.service.list_foods(keyword="粿条")
        self.assertEqual(result["list"][0]["avg_rating"], 4.5)

    def test_get_detail_success(self):
        """详情包含分类、标签与评分人数。"""
        detail = self.service.get_detail(self.food_ids[0])
        self.assertEqual(detail["name"], "牛肉粿条")
        self.assertEqual(detail["category"], "面食")
        self.assertEqual(detail["tags"], ["清淡"])
        self.assertEqual(detail["avg_rating"], 4.5)
        self.assertEqual(detail["rating_count"], 2)

    def test_get_detail_not_found(self):
        """不存在的 ID 返回 None。"""
        self.assertIsNone(self.service.get_detail(99999))

    def test_get_detail_offline(self):
        """已下架美食不返回详情。"""
        self.assertIsNone(self.service.get_detail(self.food_ids[4]))

    def test_list_related_ranks_same_category_first(self):
        """相关推荐排除自身，同分类优先。"""
        related = self.service.list_related(self.food_ids[0])
        ids = [item["food_id"] for item in related]
        self.assertNotIn(self.food_ids[0], ids)
        self.assertLessEqual(len(related), 4)
        self.assertEqual(related[0]["name"], "重庆小面")

    def test_list_related_limit(self):
        self.assertEqual(len(self.service.list_related(self.food_ids[0], limit=1)), 1)

    def test_list_related_offline_returns_empty(self):
        self.assertEqual(self.service.list_related(self.food_ids[4]), [])

    def test_list_same_merchant(self):
        """同商家其他菜品：排除自身与下架菜品。"""
        for idx in (0, 1, 4):
            food = self.session.get(Food, self.food_ids[idx])
            food.location = "春晖园 · 测试档口"
        self.session.commit()

        result = self.service.list_same_merchant(self.food_ids[0])
        self.assertEqual([item["name"] for item in result], ["重庆小面"])

    def test_list_same_merchant_without_location(self):
        self.assertEqual(self.service.list_same_merchant(self.food_ids[2]), [])

    def test_list_categories_and_tags(self):
        """分类与标签接口返回完整数据。"""
        self.assertEqual(len(self.service.list_categories()), 3)
        self.assertEqual(len(self.service.list_tags()), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
