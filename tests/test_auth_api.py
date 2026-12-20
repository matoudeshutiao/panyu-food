# -*- coding: utf-8 -*-
"""认证接口测试：注册、登录、鉴权。"""
import os
import shutil
import tempfile
import unittest

from app import create_app, extensions
from app.extensions import reset_engine


class AuthApiTest(unittest.TestCase):
    """使用临时数据库启动应用，通过 test_client 调接口。"""

    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.mkdtemp()
        db_path = os.path.join(cls.tmpdir, "auth_test.db").replace("\\", "/")
        uri = f"sqlite:///{db_path}"
        reset_engine(uri)

        class TestConfig:
            SQLALCHEMY_DATABASE_URI = uri
            SQLALCHEMY_ECHO = False

        cls.app = create_app(TestConfig)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()

    @classmethod
    def tearDownClass(cls):
        extensions.db_session.remove()
        shutil.rmtree(cls.tmpdir, ignore_errors=True)

    def test_register_login_profile(self):
        resp = self.client.post(
            "/api/auth/register",
            json={"username": "user1", "password": "123456", "email": "user1@example.com"},
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.get_json()["code"], 0)

        resp = self.client.post(
            "/api/auth/login", json={"username": "user1", "password": "123456"}
        )
        self.assertEqual(resp.status_code, 200)
        token = resp.get_json()["data"]["token"]

        resp = self.client.get(
            "/api/user/profile", headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["data"]["username"], "user1")

    def test_duplicate_register(self):
        self.client.post("/api/auth/register", json={"username": "user2", "password": "123456"})
        resp = self.client.post(
            "/api/auth/register", json={"username": "user2", "password": "123456"}
        )
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.get_json()["code"], 1002)

    def test_login_wrong_password(self):
        self.client.post("/api/auth/register", json={"username": "user3", "password": "123456"})
        resp = self.client.post(
            "/api/auth/login", json={"username": "user3", "password": "bad"}
        )
        self.assertEqual(resp.status_code, 401)

    def test_profile_without_token(self):
        resp = self.client.get("/api/user/profile")
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.get_json()["code"], 1004)

    def test_change_password_flow(self):
        self.client.post(
            "/api/auth/register", json={"username": "user5", "password": "123456"}
        )
        resp = self.client.post(
            "/api/auth/login", json={"username": "user5", "password": "123456"}
        )
        token = resp.get_json()["data"]["token"]
        headers = {"Authorization": f"Bearer {token}"}

        resp = self.client.put(
            "/api/user/password",
            json={"old_password": "123456", "new_password": "654321"},
            headers=headers,
        )
        self.assertEqual(resp.status_code, 200)

        resp = self.client.post(
            "/api/auth/login", json={"username": "user5", "password": "654321"}
        )
        self.assertEqual(resp.status_code, 200)

    def test_change_password_wrong_old(self):
        self.client.post(
            "/api/auth/register", json={"username": "user6", "password": "123456"}
        )
        resp = self.client.post(
            "/api/auth/login", json={"username": "user6", "password": "123456"}
        )
        token = resp.get_json()["data"]["token"]

        resp = self.client.put(
            "/api/user/password",
            json={"old_password": "wrong", "new_password": "654321"},
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json()["code"], 1003)

    def test_change_password_requires_login(self):
        resp = self.client.put("/api/user/password", json={})
        self.assertEqual(resp.status_code, 401)

    def test_update_email_flow(self):
        self.client.post(
            "/api/auth/register",
            json={"username": "user7", "password": "123456", "email": "u7@example.com"},
        )
        resp = self.client.post(
            "/api/auth/login", json={"username": "user7", "password": "123456"}
        )
        token = resp.get_json()["data"]["token"]
        headers = {"Authorization": f"Bearer {token}"}

        resp = self.client.put(
            "/api/user/email",
            json={"email": "new7@example.com"},
            headers=headers,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["data"]["email"], "new7@example.com")

        resp = self.client.put(
            "/api/user/email", json={"email": "bad"}, headers=headers
        )
        self.assertEqual(resp.status_code, 400)

    def test_update_email_requires_login(self):
        resp = self.client.put("/api/user/email", json={"email": "a@b.com"})
        self.assertEqual(resp.status_code, 401)

    def test_register_short_password(self):
        resp = self.client.post(
            "/api/auth/register", json={"username": "user4", "password": "1"}
        )
        self.assertEqual(resp.status_code, 400)


if __name__ == "__main__":
    unittest.main()
