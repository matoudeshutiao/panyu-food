# -*- coding: utf-8 -*-
"""管理端业务逻辑测试：统计、上下架、评论治理。"""
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import Base, Category, Comment, Food, User
from app.repositories.comment_repository import CommentRepository
from app.repositories.food_repository import FoodRepository
from app.repositories.user_repository import UserRepository
from app.services.admin_service import AdminError, AdminService


class AdminServiceTest(unittest.TestCase):
    """使用内存 SQLite，不依赖 Flask。"""

    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine)()

        category = Category(name="面食")
        admin = User(username="admin", password="x", role=1)
        alice = User(username="alice", password="x", role=0)
        self.session.add_all([category, admin, alice])
        self.session.flush()

        self.online = Food(
            name="牛肉粿条",
            category_id=category.category_id,
            price_min=15,
            price_max=25,
            status=1,
        )
        self.offline = Food(
            name="下架面食",
            category_id=category.category_id,
            price_min=10,
            price_max=15,
            status=0,
        )
        self.session.add_all([self.online, self.offline])
        self.session.flush()

        self.visible = Comment(
            user_id=alice.user_id,
            food_id=self.online.food_id,
            content="好吃",
            status=1,
        )
        self.hidden = Comment(
            user_id=alice.user_id,
            food_id=self.online.food_id,
            content="广告内容",
            status=0,
        )
        self.session.add_all([self.visible, self.hidden])
        self.session.commit()

        self.service = AdminService(
            FoodRepository(self.session),
            UserRepository(self.session),
            CommentRepository(self.session),
        )

    def tearDown(self):
        self.session.close()
        Base.metadata.drop_all(self.engine)

    def test_overview_counts(self):
        overview = self.service.overview()
        self.assertEqual(overview["food_total"], 2)
        self.assertEqual(overview["food_online"], 1)
        self.assertEqual(overview["user_total"], 2)
        self.assertEqual(overview["comment_total"], 2)
        self.assertEqual(overview["comment_hidden"], 1)

    def test_list_foods_includes_offline(self):
        foods = self.service.list_foods()
        self.assertEqual(len(foods), 2)
        statuses = {food["name"]: food["status"] for food in foods}
        self.assertEqual(statuses["下架面食"], 0)
        self.assertEqual(foods[0]["category"], "面食")

    def test_toggle_food_status(self):
        self.service.toggle_food(self.online.food_id)
        self.assertEqual(self.service.list_foods()[0]["status"], 0)
        self.service.toggle_food(self.online.food_id)
        self.assertEqual(self.service.list_foods()[0]["status"], 1)

    def test_toggle_missing_food(self):
        with self.assertRaises(AdminError) as ctx:
            self.service.toggle_food(9999)
        self.assertEqual(ctx.exception.code, 4004)

    def test_hide_and_restore_comment(self):
        self.service.set_comment_status(self.visible.comment_id, 0)
        self.assertEqual(
            self.session.get(Comment, self.visible.comment_id).status, 0
        )
        self.service.set_comment_status(self.visible.comment_id, 1)
        self.assertEqual(
            self.session.get(Comment, self.visible.comment_id).status, 1
        )

    def test_invalid_comment_status(self):
        for status in ("abc", 2, None):
            with self.assertRaises(AdminError) as ctx:
                self.service.set_comment_status(self.visible.comment_id, status)
            self.assertEqual(ctx.exception.code, 4001)

    def test_delete_comment(self):
        self.service.delete_comment(self.visible.comment_id)
        self.assertIsNone(self.session.get(Comment, self.visible.comment_id))

    def test_delete_missing_comment(self):
        with self.assertRaises(AdminError) as ctx:
            self.service.delete_comment(9999)
        self.assertEqual(ctx.exception.code, 4004)

    def test_list_comments_includes_hidden_and_names(self):
        comments = self.service.list_comments()
        self.assertEqual(len(comments), 2)
        statuses = {c["content"]: c["status"] for c in comments}
        self.assertEqual(statuses["广告内容"], 0)
        self.assertEqual(comments[0]["username"], "alice")
        self.assertEqual(comments[0]["food_name"], "牛肉粿条")


if __name__ == "__main__":
    unittest.main()
