# -*- coding: utf-8 -*-
"""管理后台页面测试：访问控制、页面渲染、上架切换、评论隐藏。"""
import os
import shutil
import tempfile
import unittest

from werkzeug.security import generate_password_hash

from app import create_app, extensions
from app.extensions import reset_engine
from app.models import Category, Comment, Food, User


class AdminViewsTest(unittest.TestCase):
    """通过 test_client 模拟页面操作。"""

    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.mkdtemp()
        db_path = os.path.join(cls.tmpdir, "admin_test.db").replace("\\", "/")
        uri = f"sqlite:///{db_path}"
        reset_engine(uri)

        class TestConfig:
            SQLALCHEMY_DATABASE_URI = uri
            SQLALCHEMY_ECHO = False

        cls.app = create_app(TestConfig)
        cls.app.config["TESTING"] = True
        cls.food_id, cls.comment_id = cls._seed()

    @classmethod
    def tearDownClass(cls):
        extensions.db_session.remove()
        shutil.rmtree(cls.tmpdir, ignore_errors=True)

    @classmethod
    def _seed(cls):
        session = extensions.db_session()
        try:
            category = Category(name="面食")
            admin = User(
                username="admin",
                password=generate_password_hash("123456"),
                role=1,
            )
            student = User(
                username="student",
                password=generate_password_hash("123456"),
                role=0,
            )
            session.add_all([category, admin, student])
            session.flush()

            food = Food(
                name="测试拉面",
                category_id=category.category_id,
                price_min=15,
                price_max=20,
                status=1,
            )
            session.add(food)
            session.flush()
            comment = Comment(
                user_id=student.user_id,
                food_id=food.food_id,
                content="测试评论",
                status=1,
            )
            session.add(comment)
            session.commit()
            return food.food_id, comment.comment_id
        finally:
            session.close()

    def setUp(self):
        self.client = self.app.test_client()

    def _login(self, username):
        return self.client.post(
            "/login", data={"username": username, "password": "123456"}
        )

    def test_not_logged_redirects_to_login(self):
        resp = self.client.get("/admin")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login", resp.headers["Location"])

    def test_student_forbidden(self):
        self._login("student")
        resp = self.client.get("/admin")
        self.assertEqual(resp.status_code, 403)
        self.assertIn("只有管理员", resp.get_data(as_text=True))

    def test_admin_page_renders(self):
        self._login("admin")
        resp = self.client.get("/admin")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("管理后台", html)
        self.assertIn("美食管理", html)
        self.assertIn("测试拉面", html)
        self.assertIn("分类分布", html)
        self.assertIn("评分排行", html)
        self.assertIn("用户管理", html)

    def test_admin_food_search(self):
        self._login("admin")
        html = self.client.get("/admin?q=测试").get_data(as_text=True)
        self.assertIn("测试拉面", html)

        html = self.client.get("/admin?q=不存在").get_data(as_text=True)
        self.assertIn("没有找到符合条件的菜品", html)

        html = self.client.get("/admin?status=1").get_data(as_text=True)
        self.assertNotIn("没有找到符合条件的菜品", html)

    def test_admin_comment_search(self):
        self._login("admin")
        html = self.client.get("/admin?cq=测试").get_data(as_text=True)
        self.assertIn("测试评论", html)

        html = self.client.get("/admin?cq=不存在").get_data(as_text=True)
        self.assertIn("没有找到符合条件的评论", html)

        html = self.client.get("/admin?cstatus=1").get_data(as_text=True)
        self.assertIn("测试评论", html)

    def test_admin_user_search(self):
        self._login("admin")
        html = self.client.get("/admin?uq=student").get_data(as_text=True)
        self.assertIn("student", html)
        html = self.client.get("/admin?uq=不存在").get_data(as_text=True)
        self.assertIn("没有找到符合条件的用户", html)

    def test_admin_toggle_food(self):
        self._login("admin")
        resp = self.client.post(f"/admin/foods/{self.food_id}/toggle")
        self.assertEqual(resp.status_code, 302)

        session = extensions.db_session()
        try:
            self.assertEqual(session.get(Food, self.food_id).status, 0)
        finally:
            session.close()

        # 恢复上架，避免影响其他测试
        self.client.post(f"/admin/foods/{self.food_id}/toggle")

    def test_admin_new_food_form_renders(self):
        self._login("admin")
        resp = self.client.get("/admin/foods/new")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("新增美食", resp.get_data(as_text=True))

    def test_admin_create_food(self):
        self._login("admin")
        session = extensions.db_session()
        try:
            category_id = session.query(Category).first().category_id
        finally:
            session.close()

        resp = self.client.post(
            "/admin/foods/new",
            data={
                "name": "视图新增菜品",
                "category_id": str(category_id),
                "price_min": "12",
                "price_max": "18",
                "distance": "300",
                "taste": "清淡",
                "business_hours": "10:00-20:00",
                "location": "测试食堂",
                "description": "页面新增",
                "tag_ids": [],
            },
        )
        self.assertEqual(resp.status_code, 302)

        session = extensions.db_session()
        try:
            food = session.query(Food).filter(Food.name == "视图新增菜品").first()
            self.assertIsNotNone(food)
            self.assertEqual(float(food.price_max), 18.0)
        finally:
            session.close()

    def test_admin_edit_food(self):
        session = extensions.db_session()
        try:
            category_id = session.query(Category).first().category_id
            food = Food(
                name="待编辑菜品",
                category_id=category_id,
                price_min=10,
                price_max=20,
                status=1,
            )
            session.add(food)
            session.commit()
            food_id = food.food_id
        finally:
            session.close()

        self._login("admin")
        resp = self.client.get(f"/admin/foods/{food_id}/edit")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("待编辑菜品", resp.get_data(as_text=True))

        resp = self.client.post(
            f"/admin/foods/{food_id}/edit",
            data={
                "name": "已编辑菜品",
                "category_id": str(category_id),
                "price_min": "11",
                "price_max": "21",
                "distance": "",
                "taste": "重口",
                "business_hours": "",
                "location": "",
                "description": "",
                "tag_ids": [],
            },
        )
        self.assertEqual(resp.status_code, 302)

        session = extensions.db_session()
        try:
            food = session.get(Food, food_id)
            self.assertEqual(food.name, "已编辑菜品")
            self.assertEqual(float(food.price_max), 21.0)
        finally:
            session.close()

    def test_export_foods_csv(self):
        self._login("admin")
        resp = self.client.get("/admin/export/foods.csv")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/csv", resp.content_type)
        self.assertIn("attachment", resp.headers["Content-Disposition"])
        text = resp.get_data(as_text=True)
        self.assertIn("名称", text)
        self.assertIn("测试拉面", text)

    def test_export_comments_csv(self):
        self._login("admin")
        resp = self.client.get("/admin/export/comments.csv")
        self.assertEqual(resp.status_code, 200)
        text = resp.get_data(as_text=True)
        self.assertIn("用户", text)
        self.assertIn("测试评论", text)

    def test_export_requires_admin(self):
        resp = self.client.get("/admin/export/foods.csv")
        self.assertEqual(resp.status_code, 302)
        self._login("student")
        resp = self.client.get("/admin/export/foods.csv")
        self.assertEqual(resp.status_code, 403)

    def test_admin_toggle_user(self):
        session = extensions.db_session()
        try:
            student = session.query(User).filter(User.username == "student").first()
            student_id = student.user_id
        finally:
            session.close()

        self._login("admin")
        self.client.post(f"/admin/users/{student_id}/toggle")
        session = extensions.db_session()
        try:
            self.assertEqual(session.get(User, student_id).status, 0)
        finally:
            session.close()

        # 恢复，避免影响其他用例
        self.client.post(f"/admin/users/{student_id}/toggle")
        session = extensions.db_session()
        try:
            self.assertEqual(session.get(User, student_id).status, 1)
        finally:
            session.close()

    def test_admin_hide_comment(self):
        self._login("admin")
        resp = self.client.post(
            f"/admin/comments/{self.comment_id}/status", data={"status": "0"}
        )
        self.assertEqual(resp.status_code, 302)

        session = extensions.db_session()
        try:
            self.assertEqual(session.get(Comment, self.comment_id).status, 0)
        finally:
            session.close()


if __name__ == "__main__":
    unittest.main()
