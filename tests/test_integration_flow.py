# -*- coding: utf-8 -*-
"""集成测试：跨模块的接口交互与页面流程。

覆盖「登录 → 评分 → 评论 → 收藏 → 管理端审核」的完整链路，
使用临时 SQLite 数据库与 Flask test_client，验证接口层、业务层、
数据访问层与页面层的集成是否正确。
"""
import os
import shutil
import tempfile
import unittest

from werkzeug.security import generate_password_hash

from app import create_app, extensions
from app.extensions import reset_engine
from app.models import Category, Comment, Food, User


class IntegrationFlowTest(unittest.TestCase):
    """按用户操作顺序串联多个模块的集成测试。"""

    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.mkdtemp()
        db_path = os.path.join(cls.tmpdir, "integration_test.db").replace("\\", "/")
        uri = f"sqlite:///{db_path}"
        reset_engine(uri)

        class TestConfig:
            SQLALCHEMY_DATABASE_URI = uri
            SQLALCHEMY_ECHO = False

        cls.app = create_app(TestConfig)
        cls.app.config["TESTING"] = True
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
            session.add_all([
                User(username="student", password=generate_password_hash("123456"), role=0),
                User(username="admin", password=generate_password_hash("123456"), role=1),
            ])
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

    def setUp(self):
        self.client = self.app.test_client()

    def _login(self, client, username):
        """通过页面表单登录，Cookie 由 test_client 自动保存。"""
        return client.post(
            "/login",
            data={"username": username, "password": "123456"},
            follow_redirects=False,
        )

    def test_student_full_flow(self):
        """学生：评分 → 评论 → 收藏 → 我的收藏，各模块结果互相可见。"""
        self._login(self.client, "student")

        resp = self.client.post(
            f"/foods/{self.food_id}/rating",
            data={"score": "5"},
            follow_redirects=True,
        )
        self.assertIn("评分已提交", resp.get_data(as_text=True))

        resp = self.client.post(
            f"/foods/{self.food_id}/comments",
            data={"content": "汤头很鲜"},
            follow_redirects=True,
        )
        self.assertIn("评论已发表", resp.get_data(as_text=True))

        resp = self.client.get(f"/foods/{self.food_id}")
        html = resp.get_data(as_text=True)
        self.assertIn("汤头很鲜", html)
        self.assertIn("你已评 5 星", html)

        resp = self.client.post(
            f"/foods/{self.food_id}/favorite/toggle", follow_redirects=True
        )
        self.assertIn("已加入收藏", resp.get_data(as_text=True))

        resp = self.client.get("/favorites")
        self.assertIn("测试拉面", resp.get_data(as_text=True))

    def test_unauthenticated_redirect_and_forbidden(self):
        """未登录访问受保护页面跳转登录；学生访问后台返回 403。"""
        resp = self.client.get("/favorites")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login", resp.headers["Location"])

        resp = self.client.post(f"/foods/{self.food_id}/rating", data={"score": "5"})
        self.assertEqual(resp.status_code, 302)

        self._login(self.client, "student")
        resp = self.client.get("/admin")
        self.assertEqual(resp.status_code, 403)

    def test_home_shows_personalized_recommendation(self):
        """收藏美食后，首页出现「为你推荐」区域。"""
        self._login(self.client, "student")
        self.client.post(f"/foods/{self.food_id}/favorite/toggle")

        html = self.client.get("/").get_data(as_text=True)
        self.assertIn("为你推荐", html)

        # 还原收藏状态，避免影响其他用例
        self.client.post(f"/foods/{self.food_id}/favorite/toggle")

    def test_settings_page_saves_preferences(self):
        """登录后可在设置页保存素食与忌口偏好。"""
        self._login(self.client, "student")
        resp = self.client.get("/settings")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("饮食偏好", resp.get_data(as_text=True))

        resp = self.client.post(
            "/settings", data={"vegan": "on", "avoid_tags": []}
        )
        self.assertEqual(resp.status_code, 302)

        from app.models import UserPreference

        session = extensions.db_session()
        try:
            row = session.get(UserPreference, 1)
            self.assertIsNotNone(row)
            self.assertEqual(row.vegan, 1)
        finally:
            session.close()

    def test_detail_comment_pagination(self):
        """评论超过 5 条时详情页出现分页链接。"""
        self._login(self.client, "student")
        try:
            for index in range(6):
                self.client.post(
                    f"/foods/{self.food_id}/comments",
                    data={"content": f"分页评论{index}"},
                )
            html = self.client.get(f"/foods/{self.food_id}").get_data(as_text=True)
            self.assertIn("第 1 / 2 页", html)
            self.assertIn("comment_page=2", html)
        finally:
            session = extensions.db_session()
            try:
                session.query(Comment).filter(
                    Comment.content.like("分页评论%")
                ).delete()
                session.commit()
            finally:
                session.close()

    def test_change_password_wrong_old_shows_error(self):
        """页面修改密码：原密码错误时提示且不修改。"""
        self._login(self.client, "student")
        resp = self.client.post(
            "/settings/password",
            data={
                "old_password": "wrong",
                "new_password": "654321",
                "confirm": "654321",
            },
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("原密码错误", resp.get_data(as_text=True))

    def test_my_comments_page(self):
        """我的评论页需要登录，登录后可访问。"""
        resp = self.client.get("/my-comments")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login", resp.headers["Location"])

        self._login(self.client, "student")
        resp = self.client.get("/my-comments")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("我的评论", resp.get_data(as_text=True))

    def test_settings_update_email(self):
        """设置页修改邮箱：格式错误提示，成功后改回原邮箱。"""
        self._login(self.client, "student")
        resp = self.client.post("/settings/email", data={"email": "bad"})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("邮箱格式不正确", resp.get_data(as_text=True))

        resp = self.client.post(
            "/settings/email", data={"email": "student_new@example.com"}
        )
        self.assertEqual(resp.status_code, 302)

        session = extensions.db_session()
        try:
            user = session.query(User).filter(User.username == "student").first()
            self.assertEqual(user.email, "student_new@example.com")
            user.email = "student@example.com"
            session.commit()
        finally:
            session.close()

    def test_admin_hide_comment_affects_detail(self):
        """管理员隐藏评论后，前台详情页不再展示；恢复后重新出现。"""
        self._login(self.client, "student")
        self.client.post(
            f"/foods/{self.food_id}/comments", data={"content": "待审核评论"}
        )

        session = extensions.db_session()
        try:
            comment_id = (
                session.query(Comment)
                .filter(Comment.content == "待审核评论")
                .first()
                .comment_id
            )
        finally:
            session.close()

        admin_client = self.app.test_client()
        self._login(admin_client, "admin")
        admin_client.post(
            f"/admin/comments/{comment_id}/status", data={"status": "0"}
        )
        html = self.client.get(f"/foods/{self.food_id}").get_data(as_text=True)
        self.assertNotIn("待审核评论", html)

        admin_client.post(
            f"/admin/comments/{comment_id}/status", data={"status": "1"}
        )
        html = self.client.get(f"/foods/{self.food_id}").get_data(as_text=True)
        self.assertIn("待审核评论", html)


if __name__ == "__main__":
    unittest.main()
