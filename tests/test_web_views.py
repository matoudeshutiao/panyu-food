# -*- coding: utf-8 -*-
"""页面路由测试：列表页、筛选、详情页、404。"""
import os
import tempfile
import unittest

from app import create_app
from app import extensions
from app.extensions import reset_engine
from app.models import Category, Food, Rating, Tag


class WebViewsTest(unittest.TestCase):
    """服务端渲染页面的冒烟测试。"""

    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.mkdtemp()
        db_path = os.path.join(cls.tmpdir, "web_test.db").replace("\\", "/")
        uri = f"sqlite:///{db_path}"

        # 用独立的临时数据库，避免影响 data/panyu_food.db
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
        import shutil
        shutil.rmtree(cls.tmpdir, ignore_errors=True)

    @classmethod
    def _seed(cls):
        """写入最小测试数据。"""
        session = extensions.db_session()
        try:
            cat = Category(name="面食")
            session.add(cat)
            light = Tag(name="清淡", type="口味")
            protein = Tag(name="高蛋白", type="营养")
            session.add_all([light, protein])
            session.flush()

            food = Food(
                name="测试拉面",
                category_id=cat.category_id,
                price_min=10,
                price_max=20,
                taste="清淡",
                business_hours="10:00-21:00",
                location="测试食堂",
                distance=100,
                status=1,
            )
            food.tags = [light, protein]
            session.add(food)
            session.flush()

            session.add(Rating(user_id=1, food_id=food.food_id, score=5))
            session.commit()
        finally:
            session.close()

    def test_index_contains_food(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("番禺食光", html)
        self.assertIn("测试拉面", html)

    def test_index_filter_by_tag(self):
        resp = self.client.get("/?tag=清淡")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("测试拉面", resp.get_data(as_text=True))

    def test_index_filter_no_match(self):
        resp = self.client.get("/?tag=不存在的标签")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("没有找到符合条件的美食", resp.get_data(as_text=True))

    def test_index_keyword_highlight(self):
        """搜索关键词在结果标题中高亮，且做了 HTML 转义。"""
        html = self.client.get("/?keyword=拉面").get_data(as_text=True)
        self.assertIn("<mark>拉面</mark>", html)

        html = self.client.get("/").get_data(as_text=True)
        self.assertNotIn("<mark>", html)

        # 关键词里的 HTML 特殊字符不应注入
        html = self.client.get("/?keyword=<script>").get_data(as_text=True)
        self.assertNotIn("<script>", html)

    def test_detail_ok(self):
        resp = self.client.get("/foods/1")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("测试拉面", resp.get_data(as_text=True))

    def test_detail_not_found(self):
        resp = self.client.get("/foods/9999")
        self.assertEqual(resp.status_code, 404)


if __name__ == "__main__":
    unittest.main()
