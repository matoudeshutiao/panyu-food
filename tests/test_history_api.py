# -*- coding: utf-8 -*-
"""浏览历史接口测试：鉴权、记录、列表、清空。"""
import os
import shutil
import tempfile
import unittest

from app import create_app, extensions
from app.extensions import reset_engine
from app.models import Category, Food


class HistoryApiTest(unittest.TestCase):
    """使用临时数据库启动应用，通过 test_client 调接口。"""

    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.mkdtemp()
        db_path = os.path.join(cls.tmpdir, "history_test.db").replace("\\", "/")
        uri = f"sqlite:///{db_path}"
        reset_engine(uri)

        class TestConfig:
            SQLALCHEMY_DATABASE_URI = uri
            SQLALCHEMY_ECHO = False

        cls.app = create_app(TestConfig)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.food_id, cls.offline_id = cls._seed()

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
            online = Food(
                name="测试拉面",
                category_id=category.category_id,
                price_min=15,
                price_max=20,
                status=1,
            )
            offline = Food(
                name="下架面食",
                category_id=category.category_id,
                price_min=10,
                price_max=15,
                status=0,
            )
            session.add_all([online, offline])
            session.commit()
            return online.food_id, offline.food_id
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

    def test_history_requires_login(self):
        self.assertEqual(
            self.client.post(f"/api/foods/{self.food_id}/history").status_code, 401
        )
        self.assertEqual(self.client.get("/api/user/history").status_code, 401)

    def test_record_and_list(self):
        token = self._login("hist1")
        resp = self.client.post(
            f"/api/foods/{self.food_id}/history", headers=self._auth(token)
        )
        self.assertEqual(resp.status_code, 201)

        resp = self.client.get("/api/user/history", headers=self._auth(token))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.get_json()["data"]), 1)
        self.assertEqual(resp.get_json()["data"][0]["name"], "测试拉面")

    def test_clear_history(self):
        token = self._login("hist2")
        self.client.post(f"/api/foods/{self.food_id}/history", headers=self._auth(token))
        resp = self.client.delete("/api/user/history", headers=self._auth(token))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            self.client.get("/api/user/history", headers=self._auth(token)).get_json()["data"],
            [],
        )

    def test_record_offline_food(self):
        token = self._login("hist3")
        resp = self.client.post(
            f"/api/foods/{self.offline_id}/history", headers=self._auth(token)
        )
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.get_json()["code"], 4004)


if __name__ == "__main__":
    unittest.main()
