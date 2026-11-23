# -*- coding: utf-8 -*-
"""收藏接口测试：鉴权、收藏/取消、列表。"""
import os
import shutil
import tempfile
import unittest

from app import create_app, extensions
from app.extensions import reset_engine
from app.models import Category, Food


class FavoriteApiTest(unittest.TestCase):
    """使用临时数据库启动应用，通过 test_client 调接口。"""

    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.mkdtemp()
        db_path = os.path.join(cls.tmpdir, "favorite_test.db").replace("\\", "/")
        uri = f"sqlite:///{db_path}"
        reset_engine(uri)

        class TestConfig:
            SQLALCHEMY_DATABASE_URI = uri
            SQLALCHEMY_ECHO = False

        cls.app = create_app(TestConfig)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.food_id = cls._seed()

    @classmethod
    def tearDownClass(cls):
        extensions.db_session.remove()
        shutil.rmtree(cls.tmpdir, ignore_errors=True)

    @classmethod
    def _seed(cls):
        session = extensions.db_session()
        try:
            category = Category(name="面食")
            session.add(category)
            session.flush()
            food = Food(
                name="测试拉面",
                category_id=category.category_id,
                price_min=15,
                price_max=20,
                status=1,
            )
            session.add(food)
            session.commit()
            return food.food_id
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

    def test_favorite_requires_login(self):
        resp = self.client.post(f"/api/foods/{self.food_id}/favorite")
        self.assertEqual(resp.status_code, 401)
        resp = self.client.get("/api/user/favorites")
        self.assertEqual(resp.status_code, 401)

    def test_favorite_flow(self):
        token = self._login("fav1")

        resp = self.client.post(
            f"/api/foods/{self.food_id}/favorite", headers=self._auth(token)
        )
        self.assertEqual(resp.status_code, 201)

        resp = self.client.get("/api/user/favorites", headers=self._auth(token))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.get_json()["data"]), 1)

        resp = self.client.delete(
            f"/api/foods/{self.food_id}/favorite", headers=self._auth(token)
        )
        self.assertEqual(resp.status_code, 200)

        resp = self.client.get("/api/user/favorites", headers=self._auth(token))
        self.assertEqual(resp.get_json()["data"], [])

    def test_remove_missing_favorite(self):
        token = self._login("fav2")
        resp = self.client.delete(
            f"/api/foods/{self.food_id}/favorite", headers=self._auth(token)
        )
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.get_json()["code"], 3003)


if __name__ == "__main__":
    unittest.main()
