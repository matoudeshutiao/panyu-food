# -*- coding: utf-8 -*-
"""推荐接口测试：随机推荐、标签筛选、无候选。"""
import os
import shutil
import tempfile
import unittest

from app import create_app, extensions
from app.extensions import reset_engine
from app.models import Category, Food, Rating, Tag


class RecommendApiTest(unittest.TestCase):
    """使用临时数据库启动应用，通过 test_client 调推荐接口。"""

    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.mkdtemp()
        db_path = os.path.join(cls.tmpdir, "recommend_test.db").replace("\\", "/")
        uri = f"sqlite:///{db_path}"
        reset_engine(uri)

        class TestConfig:
            SQLALCHEMY_DATABASE_URI = uri
            SQLALCHEMY_ECHO = False

        cls.app = create_app(TestConfig)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls._seed()

    @classmethod
    def tearDownClass(cls):
        extensions.db_session.remove()
        shutil.rmtree(cls.tmpdir, ignore_errors=True)

    @classmethod
    def _seed(cls):
        """一条上架拉面、一条下架面食、一条无标签盖浇饭。"""
        session = extensions.db_session()
        try:
            category = Category(name="面食")
            light = Tag(name="清淡", type="口味")
            heavy = Tag(name="重口", type="口味")
            session.add_all([category, light, heavy])
            session.flush()

            noodles = Food(
                name="测试拉面",
                category_id=category.category_id,
                price_min=15,
                price_max=20,
                status=1,
            )
            noodles.tags = [light]
            offline = Food(
                name="下架面食",
                category_id=category.category_id,
                price_min=10,
                price_max=15,
                status=0,
            )
            offline.tags = [heavy]
            rice = Food(
                name="盖浇饭",
                category_id=category.category_id,
                price_min=18,
                price_max=25,
                status=1,
            )
            session.add_all([noodles, offline, rice])
            session.flush()
            session.add(Rating(user_id=1, food_id=noodles.food_id, score=5))
            session.commit()
        finally:
            session.close()

    def test_recommend_ok(self):
        resp = self.client.get("/api/recommend")
        self.assertEqual(resp.status_code, 200)
        body = resp.get_json()
        self.assertEqual(body["code"], 0)
        self.assertIn("food", body["data"])
        self.assertTrue(body["data"]["reason"])

    def test_recommend_only_returns_online_food(self):
        """多抽几次，下架菜品始终不出现。"""
        for _ in range(10):
            body = self.client.get("/api/recommend").get_json()
            self.assertNotEqual(body["data"]["food"]["name"], "下架面食")

    def test_recommend_by_tag(self):
        body = self.client.get("/api/recommend?tag=清淡").get_json()
        self.assertEqual(body["code"], 0)
        self.assertEqual(body["data"]["food"]["name"], "测试拉面")
        self.assertIn("清淡", body["data"]["reason"])

    def test_recommend_unknown_tag_returns_404(self):
        resp = self.client.get("/api/recommend?tag=不存在的标签")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.get_json()["code"], 4004)

    def test_recommend_offline_only_tag_returns_404(self):
        """标签只命中下架菜品时，也不退回到全量推荐。"""
        resp = self.client.get("/api/recommend?tag=重口")
        self.assertEqual(resp.status_code, 404)


if __name__ == "__main__":
    unittest.main()
