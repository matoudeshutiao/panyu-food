# -*- coding: utf-8 -*-
"""个性化推荐接口测试：鉴权、根据收藏返回结果。"""
import os
import shutil
import tempfile
import unittest

from app import create_app, extensions
from app.extensions import reset_engine
from app.models import Category, Food, Tag


class PersonalizedApiTest(unittest.TestCase):
    """使用临时数据库启动应用，通过 test_client 调接口。"""

    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.mkdtemp()
        db_path = os.path.join(cls.tmpdir, "personalized_test.db").replace("\\", "/")
        uri = f"sqlite:///{db_path}"
        reset_engine(uri)

        class TestConfig:
            SQLALCHEMY_DATABASE_URI = uri
            SQLALCHEMY_ECHO = False

        cls.app = create_app(TestConfig)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.food_id, cls.ramen_id = cls._seed()

    @classmethod
    def tearDownClass(cls):
        extensions.db_session.remove()
        shutil.rmtree(cls.tmpdir, ignore_errors=True)

    @classmethod
    def _seed(cls):
        session = extensions.db_session()
        try:
            category = Category(name="面食")
            light = Tag(name="清淡", type="口味")
            session.add_all([category, light])
            session.flush()

            favorite = Food(
                name="测试拉面",
                category_id=category.category_id,
                price_min=15,
                price_max=20,
                status=1,
            )
            favorite.tags = [light]
            other = Food(
                name="另一碗面",
                category_id=category.category_id,
                price_min=15,
                price_max=22,
                status=1,
            )
            other.tags = [light]
            session.add_all([favorite, other])
            session.commit()
            return favorite.food_id, other.food_id
        finally:
            session.close()

    def _login(self, username):
        self.client.post(
            "/api/auth/register", json={"username": username, "password": "123456"}
        )
        resp = self.client.post(
            "/api/auth/login", json={"username": username, "password": "123456"}
        )
        return resp.get_json()["data"]["token"]

    @staticmethod
    def _auth(token):
        return {"Authorization": f"Bearer {token}"}

    def test_requires_login(self):
        self.assertEqual(self.client.get("/api/recommend/personalized").status_code, 401)

    def test_empty_behavior_returns_empty_list(self):
        token = self._login("personal1")
        resp = self.client.get(
            "/api/recommend/personalized", headers=self._auth(token)
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["data"], [])

    def test_favorite_produces_recommendation(self):
        token = self._login("personal2")
        self.client.post(
            f"/api/foods/{self.food_id}/favorite", headers=self._auth(token)
        )

        resp = self.client.get(
            "/api/recommend/personalized", headers=self._auth(token)
        )
        self.assertEqual(resp.status_code, 200)
        names = [item["name"] for item in resp.get_json()["data"]]
        self.assertIn("另一碗面", names)


if __name__ == "__main__":
    unittest.main()
