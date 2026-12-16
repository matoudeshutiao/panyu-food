# -*- coding: utf-8 -*-
"""评分评论业务逻辑测试：评分范围、重复评分、评论校验、权限。"""
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import Base, Category, Comment, Food, Rating, User
from app.repositories.comment_repository import CommentRepository
from app.repositories.food_repository import FoodRepository
from app.repositories.rating_repository import RatingRepository
from app.repositories.user_repository import UserRepository
from app.services.comment_service import CommentError, CommentService


class CommentServiceTest(unittest.TestCase):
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
        self.alice = User(username="alice", password="x", role=0)
        self.bob = User(username="bob", password="x", role=0)
        self.admin = User(username="admin", password="x", role=1)
        self.session.add_all([category, self.alice, self.bob, self.admin])
        self.session.flush()

        self.food = Food(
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
        self.session.add_all([self.food, self.offline])
        self.session.commit()

        self.service = CommentService(
            FoodRepository(self.session),
            RatingRepository(self.session),
            CommentRepository(self.session),
            UserRepository(self.session),
        )

    def tearDown(self):
        self.session.close()
        Base.metadata.drop_all(self.engine)

    def test_submit_rating_success(self):
        result = self.service.submit_rating(self.alice.user_id, self.food.food_id, 4)
        self.assertEqual(result["score"], 4)
        self.assertEqual(result["avg_rating"], 4.0)
        self.assertEqual(self.service.get_my_rating(self.alice.user_id, self.food.food_id), 4)

    def test_submit_rating_twice_updates_instead_of_adding(self):
        self.service.submit_rating(self.alice.user_id, self.food.food_id, 5)
        self.service.submit_rating(self.alice.user_id, self.food.food_id, 2)
        count = self.session.query(Rating).count()
        self.assertEqual(count, 1)
        self.assertEqual(self.service.get_my_rating(self.alice.user_id, self.food.food_id), 2)

    def test_submit_rating_out_of_range(self):
        for score in (0, 6, "abc", None):
            with self.assertRaises(CommentError) as ctx:
                self.service.submit_rating(self.alice.user_id, self.food.food_id, score)
            self.assertEqual(ctx.exception.code, 2001)

    def test_submit_rating_offline_food(self):
        with self.assertRaises(CommentError) as ctx:
            self.service.submit_rating(self.alice.user_id, self.offline.food_id, 5)
        self.assertEqual(ctx.exception.code, 2002)

    def test_add_comment_success(self):
        comment = self.service.add_comment(
            self.alice.user_id, self.food.food_id, "  汤头很鲜  "
        )
        self.assertEqual(comment["content"], "汤头很鲜")
        self.assertEqual(comment["username"], "alice")

    def test_add_comment_empty_or_too_long(self):
        for content in ("", "   ", None, "字" * 501):
            with self.assertRaises(CommentError) as ctx:
                self.service.add_comment(self.alice.user_id, self.food.food_id, content)
            self.assertEqual(ctx.exception.code, 2001)

    def test_list_comments_only_visible(self):
        self.service.add_comment(self.alice.user_id, self.food.food_id, "好吃")
        self.session.add(
            Comment(
                user_id=self.bob.user_id,
                food_id=self.food.food_id,
                content="被隐藏的评论",
                status=0,
            )
        )
        self.session.commit()

        result = self.service.list_comments(self.food.food_id)
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["list"][0]["content"], "好吃")

    def test_list_comments_pagination(self):
        for index in range(7):
            self.service.add_comment(
                self.alice.user_id, self.food.food_id, f"评论{index}"
            )

        first = self.service.list_comments(self.food.food_id, page=1, size=3)
        self.assertEqual(first["total"], 7)
        self.assertEqual(len(first["list"]), 3)
        self.assertEqual(first["list"][0]["content"], "评论6")  # 最新在前

        third = self.service.list_comments(self.food.food_id, page=3, size=3)
        self.assertEqual(len(third["list"]), 1)

        capped = self.service.list_comments(self.food.food_id, page=1, size=999)
        self.assertEqual(capped["size"], 50)

    def test_add_comment_with_sensitive_word(self):
        for content in ("这是广告，别信", "加微信领券"):
            with self.assertRaises(CommentError) as ctx:
                self.service.add_comment(
                    self.alice.user_id, self.food.food_id, content
                )
            self.assertEqual(ctx.exception.code, 2005)

    def test_list_my_comments(self):
        self.service.add_comment(self.alice.user_id, self.food.food_id, "alice 第一条")
        self.service.add_comment(self.bob.user_id, self.food.food_id, "bob 的评论")
        self.session.add(
            Comment(
                user_id=self.alice.user_id,
                food_id=self.food.food_id,
                content="被隐藏的评论",
                status=0,
            )
        )
        self.session.commit()

        items = self.service.list_my_comments(self.alice.user_id)
        self.assertEqual(len(items), 2)
        self.assertTrue(all(item["food_name"] == "牛肉粿条" for item in items))
        statuses = {item["content"]: item["status"] for item in items}
        self.assertEqual(statuses["被隐藏的评论"], 0)

    def test_delete_own_comment(self):
        comment = self.service.add_comment(
            self.alice.user_id, self.food.food_id, "待删除"
        )
        self.service.delete_comment(self.alice.user_id, 0, comment["comment_id"])
        result = self.service.list_comments(self.food.food_id)
        self.assertEqual(result["list"], [])
        self.assertEqual(result["total"], 0)

    def test_delete_others_comment_forbidden(self):
        comment = self.service.add_comment(
            self.alice.user_id, self.food.food_id, "alice 的评论"
        )
        with self.assertRaises(CommentError) as ctx:
            self.service.delete_comment(self.bob.user_id, 0, comment["comment_id"])
        self.assertEqual(ctx.exception.code, 2004)

    def test_admin_can_delete_any_comment(self):
        comment = self.service.add_comment(
            self.alice.user_id, self.food.food_id, "alice 的评论"
        )
        self.service.delete_comment(self.admin.user_id, 1, comment["comment_id"])
        self.assertEqual(self.service.list_comments(self.food.food_id)["list"], [])

    def test_delete_missing_comment(self):
        with self.assertRaises(CommentError) as ctx:
            self.service.delete_comment(self.alice.user_id, 0, 9999)
        self.assertEqual(ctx.exception.code, 2003)


if __name__ == "__main__":
    unittest.main()
