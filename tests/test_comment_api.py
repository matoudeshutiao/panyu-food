# -*- coding: utf-8 -*-
"""评分评论接口测试：鉴权、评分、评论列表与删除权限。"""
import os
import shutil
import tempfile
import unittest

from app import create_app, extensions
from app.extensions import reset_engine
from app.models import Category, Food


class CommentApiTest(unittest.TestCase):
    """使用临时数据库启动应用，通过 test_client 调接口。"""

    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.mkdtemp()
        db_path = os.path.join(cls.tmpdir, "comment_test.db").replace("\\", "/")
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
        """注册并登录，返回令牌。"""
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

    def test_rating_requires_login(self):
        resp = self.client.post(
            f"/api/foods/{self.food_id}/rating", json={"score": 5}
        )
        self.assertEqual(resp.status_code, 401)

    def test_rating_flow(self):
        token = self._login("rater1")

        resp = self.client.post(
            f"/api/foods/{self.food_id}/rating",
            json={"score": 5},
            headers=self._auth(token),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["data"]["avg_rating"], 5.0)

        # 重新评分只修改，不重复累计
        resp = self.client.post(
            f"/api/foods/{self.food_id}/rating",
            json={"score": 3},
            headers=self._auth(token),
        )
        self.assertEqual(resp.get_json()["data"]["avg_rating"], 3.0)

    def test_invalid_score(self):
        token = self._login("rater2")
        resp = self.client.post(
            f"/api/foods/{self.food_id}/rating",
            json={"score": 9},
            headers=self._auth(token),
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json()["code"], 2001)

    def test_comment_flow(self):
        token = self._login("commenter1")
        resp = self.client.post(
            f"/api/foods/{self.food_id}/comments",
            json={"content": "汤头很鲜"},
            headers=self._auth(token),
        )
        self.assertEqual(resp.status_code, 201)

        # 评论列表公开访问（分页结构）
        resp = self.client.get(f"/api/foods/{self.food_id}/comments")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()["data"]
        self.assertEqual(data["page"], 1)
        self.assertGreaterEqual(data["total"], 1)
        contents = [c["content"] for c in data["list"]]
        self.assertIn("汤头很鲜", contents)

    def test_my_comments_api(self):
        token = self._login("commenter3")
        self.client.post(
            f"/api/foods/{self.food_id}/comments",
            json={"content": "我的评论列表测试"},
            headers=self._auth(token),
        )
        resp = self.client.get("/api/user/comments", headers=self._auth(token))
        self.assertEqual(resp.status_code, 200)
        contents = [item["content"] for item in resp.get_json()["data"]]
        self.assertIn("我的评论列表测试", contents)

    def test_my_comments_requires_login(self):
        self.assertEqual(self.client.get("/api/user/comments").status_code, 401)

    def test_sensitive_comment_rejected(self):
        token = self._login("commenter2")
        resp = self.client.post(
            f"/api/foods/{self.food_id}/comments",
            json={"content": "加微信领优惠券"},
            headers=self._auth(token),
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json()["code"], 2005)

    def test_delete_others_comment_forbidden(self):
        owner = self._login("owner1")
        other = self._login("other1")
        resp = self.client.post(
            f"/api/foods/{self.food_id}/comments",
            json={"content": "owner 的评论"},
            headers=self._auth(owner),
        )
        comment_id = resp.get_json()["data"]["comment_id"]

        resp = self.client.delete(
            f"/api/comments/{comment_id}", headers=self._auth(other)
        )
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.get_json()["code"], 2004)

        resp = self.client.delete(
            f"/api/comments/{comment_id}", headers=self._auth(owner)
        )
        self.assertEqual(resp.status_code, 200)


if __name__ == "__main__":
    unittest.main()
