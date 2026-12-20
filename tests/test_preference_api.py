# -*- coding: utf-8 -*-
"""偏好接口测试：读写、校验与推荐过滤。"""
import os
import shutil
import tempfile
import unittest

from app import create_app, extensions
from app.extensions import reset_engine
from app.models import Category, Food, Tag


class PreferenceApiTest(unittest.TestCase):
    """使用临时数据库启动应用，通过 test_client 调接口。"""

    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.mkdtemp()
        db_path = os.path.join(cls.tmpdir, "preference_test.db").replace("\\", "/")
        uri = f"sqlite:///{db_path}"
        reset_engine(uri)

        class TestConfig:
            SQLALCHEMY_DATABASE_URI = uri
            SQLALCHEMY_ECHO = False

        cls.app = create_app(TestConfig)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls.veg_id, cls.meat_id = cls._seed()

    @classmethod
    def tearDownClass(cls):
        extensions.db_session.remove()
        shutil.rmtree(cls.tmpdir, ignore_errors=True)

    @classmethod
    def _seed(cls):
        session = extensions.db_session()
        try:
            category = Category(name="面食")
            vegan_tag = Tag(name="可素", type="饮食")
            spicy = Tag(name="重口", type="口味")
            session.add_all([category, vegan_tag, spicy])
            session.flush()

            veg = Food(
                name="素面",
                category_id=category.category_id,
                price_min=10,
                price_max=15,
                status=1,
            )
            veg.tags = [vegan_tag]
            meat = Food(
                name="辣子鸡",
                category_id=category.category_id,
                price_min=18,
                price_max=28,
                status=1,
            )
            meat.tags = [spicy]
            session.add_all([veg, meat])
            session.commit()
            return veg.food_id, meat.food_id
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
        self.assertEqual(self.client.get("/api/user/preferences").status_code, 401)
        self.assertEqual(
            self.client.put("/api/user/preferences", json={}).status_code, 401
        )

    def test_default_and_update(self):
        token = self._login("pref1")
        resp = self.client.get("/api/user/preferences", headers=self._auth(token))
        self.assertEqual(
            resp.get_json()["data"],
            {"vegan": False, "avoid_tags": [], "like_tags": []},
        )

        resp = self.client.put(
            "/api/user/preferences",
            json={"vegan": True, "avoid_tags": ["重口"], "like_tags": ["可素"]},
            headers=self._auth(token),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.get_json()["data"]["vegan"])

        resp = self.client.get("/api/user/preferences", headers=self._auth(token))
        self.assertEqual(resp.get_json()["data"]["avoid_tags"], ["重口"])
        self.assertEqual(resp.get_json()["data"]["like_tags"], ["可素"])

    def test_like_tags_drive_personalized(self):
        token = self._login("pref5")
        resp = self.client.put(
            "/api/user/preferences",
            json={"vegan": False, "avoid_tags": [], "like_tags": ["重口"]},
            headers=self._auth(token),
        )
        self.assertEqual(resp.get_json()["data"]["like_tags"], ["重口"])
        body = self.client.get(
            "/api/recommend/personalized", headers=self._auth(token)
        ).get_json()
        self.assertTrue(body["data"])
        self.assertEqual(body["data"][0]["name"], "辣子鸡")

    def test_unknown_tag_rejected(self):
        token = self._login("pref2")
        resp = self.client.put(
            "/api/user/preferences",
            json={"vegan": False, "avoid_tags": ["不存在"]},
            headers=self._auth(token),
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json()["code"], 4002)

    def test_random_recommendation_filtered_by_vegan(self):
        token = self._login("pref3")
        self.client.put(
            "/api/user/preferences",
            json={"vegan": True, "avoid_tags": []},
            headers=self._auth(token),
        )
        for _ in range(5):
            body = self.client.get(
                "/api/recommend", headers=self._auth(token)
            ).get_json()
            self.assertEqual(body["data"]["food"]["name"], "素面")

    def test_personalized_filtered_by_preferences(self):
        token = self._login("pref4")
        self.client.post(
            f"/api/foods/{self.meat_id}/favorite", headers=self._auth(token)
        )
        self.client.put(
            "/api/user/preferences",
            json={"vegan": True, "avoid_tags": []},
            headers=self._auth(token),
        )
        body = self.client.get(
            "/api/recommend/personalized", headers=self._auth(token)
        ).get_json()
        names = [item["name"] for item in body["data"]]
        self.assertIn("素面", names)
        self.assertNotIn("辣子鸡", names)


if __name__ == "__main__":
    unittest.main()
