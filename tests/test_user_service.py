# -*- coding: utf-8 -*-
"""用户模块业务逻辑测试：注册、登录、令牌、个人信息。"""
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import Base, User
from app.repositories.user_repository import UserRepository
from app.services.token_service import decode_token
from app.services.user_service import UserError, UserService


class UserServiceTest(unittest.TestCase):
    """使用内存 SQLite，不依赖 Flask。"""

    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine)()
        self.service = UserService(UserRepository(self.session))

    def tearDown(self):
        self.session.close()
        Base.metadata.drop_all(self.engine)

    def test_register_success(self):
        user = self.service.register("alice", "123456", "alice@example.com")
        self.assertEqual(user["username"], "alice")
        self.assertNotIn("password", user)

    def test_register_duplicate_username(self):
        self.service.register("alice", "123456")
        with self.assertRaises(UserError) as ctx:
            self.service.register("alice", "654321")
        self.assertEqual(ctx.exception.code, 1002)

    def test_register_short_password(self):
        with self.assertRaises(UserError) as ctx:
            self.service.register("bob", "123")
        self.assertEqual(ctx.exception.code, 1001)

    def test_password_is_hashed(self):
        self.service.register("alice", "123456")
        user = self.session.query(User).filter_by(username="alice").first()
        self.assertNotEqual(user.password, "123456")
        self.assertIn("$", user.password)

    def test_login_success_returns_valid_token(self):
        self.service.register("alice", "123456")
        data = self.service.login("alice", "123456")
        self.assertIn("token", data)
        payload = decode_token(data["token"])
        self.assertEqual(payload["username"], "alice")
        self.assertEqual(payload["user_id"], data["user"]["user_id"])

    def test_login_wrong_password(self):
        self.service.register("alice", "123456")
        with self.assertRaises(UserError) as ctx:
            self.service.login("alice", "wrong")
        self.assertEqual(ctx.exception.code, 1003)

    def test_change_password_success(self):
        created = self.service.register("alice", "123456")
        self.service.change_password(created["user_id"], "123456", "654321")
        with self.assertRaises(UserError) as ctx:
            self.service.login("alice", "123456")
        self.assertEqual(ctx.exception.code, 1003)
        data = self.service.login("alice", "654321")
        self.assertIn("token", data)

    def test_change_password_wrong_old(self):
        created = self.service.register("alice", "123456")
        with self.assertRaises(UserError) as ctx:
            self.service.change_password(created["user_id"], "wrong", "654321")
        self.assertEqual(ctx.exception.code, 1003)

    def test_change_password_short_new(self):
        created = self.service.register("alice", "123456")
        with self.assertRaises(UserError) as ctx:
            self.service.change_password(created["user_id"], "123456", "1")
        self.assertEqual(ctx.exception.code, 1001)

    def test_login_disabled_user(self):
        self.service.register("alice", "123456")
        user = self.session.query(User).filter_by(username="alice").first()
        user.status = 0
        self.session.commit()
        with self.assertRaises(UserError) as ctx:
            self.service.login("alice", "123456")
        self.assertEqual(ctx.exception.code, 1006)

    def test_update_email_success(self):
        created = self.service.register("alice", "123456", "a@example.com")
        user = self.service.update_email(created["user_id"], " new@example.com ")
        self.assertEqual(user["email"], "new@example.com")
        self.assertEqual(
            self.service.get_profile(created["user_id"])["email"], "new@example.com"
        )

    def test_update_email_invalid_format(self):
        created = self.service.register("alice", "123456")
        for email in ("", "not-an-email", "a@b"):
            with self.assertRaises(UserError) as ctx:
                self.service.update_email(created["user_id"], email)
            self.assertEqual(ctx.exception.code, 1001)

    def test_update_email_duplicate(self):
        self.service.register("alice", "123456", "a@example.com")
        bob = self.service.register("bob", "123456", "b@example.com")
        with self.assertRaises(UserError) as ctx:
            self.service.update_email(bob["user_id"], "a@example.com")
        self.assertEqual(ctx.exception.code, 1002)

    def test_get_profile(self):
        created = self.service.register("alice", "123456")
        profile = self.service.get_profile(created["user_id"])
        self.assertEqual(profile["username"], "alice")


if __name__ == "__main__":
    unittest.main()
