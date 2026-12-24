# -*- coding: utf-8 -*-
"""管理端业务逻辑测试：统计、上下架、评论治理。"""
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import Base, Category, Comment, Food, Rating, Tag, User
from app.repositories.comment_repository import CommentRepository
from app.repositories.food_repository import FoodRepository
from app.repositories.rating_repository import RatingRepository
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
        light = Tag(name="清淡", type="口味")
        self.session.add_all([category, admin, alice, light])
        self.session.flush()
        self.admin_user = admin
        self.alice = alice

        self.online = Food(
            name="牛肉粿条",
            category_id=category.category_id,
            price_min=15,
            price_max=25,
            status=1,
        )
        self.online.tags = [light]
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
        self.session.add_all([
            Rating(user_id=99, food_id=self.online.food_id, score=5),
            Rating(user_id=98, food_id=self.online.food_id, score=4),
        ])
        self.session.commit()

        self.service = AdminService(
            FoodRepository(self.session),
            UserRepository(self.session),
            CommentRepository(self.session),
            RatingRepository(self.session),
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

    def test_list_foods_filter_keyword_and_status(self):
        self.assertEqual(
            [food["name"] for food in self.service.list_foods(keyword="牛肉")],
            ["牛肉粿条"],
        )
        self.assertEqual(
            [food["name"] for food in self.service.list_foods(status="0")],
            ["下架面食"],
        )
        self.assertEqual(self.service.list_foods(keyword="不存在"), [])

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

    def _food_data(self, **overrides):
        data = {
            "name": "新菜品",
            "category_id": self.online.category_id,
            "price_min": "12",
            "price_max": "18",
            "distance": "500",
            "taste": "清淡",
            "business_hours": "10:00-21:00",
            "location": "测试食堂",
            "description": "测试新增",
            "tag_ids": ["1"],
        }
        data.update(overrides)
        return data

    def test_create_food_success(self):
        result = self.service.create_food(self._food_data())
        names = [food["name"] for food in self.service.list_foods()]
        self.assertIn("新菜品", names)
        self.assertTrue(result["food_id"])

    def test_create_food_invalid_price(self):
        with self.assertRaises(AdminError) as ctx:
            self.service.create_food(self._food_data(price_min="30", price_max="10"))
        self.assertEqual(ctx.exception.code, 4002)

    def test_create_food_missing_category(self):
        with self.assertRaises(AdminError) as ctx:
            self.service.create_food(self._food_data(category_id="999"))
        self.assertEqual(ctx.exception.code, 4002)

    def test_create_food_invalid_distance(self):
        with self.assertRaises(AdminError) as ctx:
            self.service.create_food(self._food_data(distance="很远"))
        self.assertEqual(ctx.exception.code, 4002)

    def test_get_food_form(self):
        form = self.service.get_food_form(self.online.food_id)
        self.assertEqual(form["name"], "牛肉粿条")
        self.assertEqual(form["price_min"], 15.0)
        self.assertEqual(len(form["tag_ids"]), 1)

    def test_update_food_success(self):
        self.service.update_food(
            self.online.food_id,
            self._food_data(name="牛肉粿条（新）", price_min="16", price_max="26"),
        )
        session = self.session
        food = session.get(Food, self.online.food_id)
        self.assertEqual(food.name, "牛肉粿条（新）")
        self.assertEqual(float(food.price_min), 16.0)

    def test_update_missing_food(self):
        with self.assertRaises(AdminError) as ctx:
            self.service.update_food(9999, self._food_data())
        self.assertEqual(ctx.exception.code, 4004)

    def test_list_users_filter_keyword_and_role(self):
        self.assertEqual([u["username"] for u in self.service.list_users(keyword="ali")], ["alice"])
        self.assertEqual([u["username"] for u in self.service.list_users(role="1")], ["admin"])
        self.assertEqual(self.service.list_users(keyword="不存在"), [])

    def test_toggle_user_status(self):
        result = self.service.toggle_user_status(self.alice.user_id)
        self.assertEqual(result["status"], 0)
        result = self.service.toggle_user_status(self.alice.user_id)
        self.assertEqual(result["status"], 1)

    def test_cannot_disable_admin(self):
        with self.assertRaises(AdminError) as ctx:
            self.service.toggle_user_status(self.admin_user.user_id)
        self.assertEqual(ctx.exception.code, 4005)

    def test_toggle_missing_user(self):
        with self.assertRaises(AdminError) as ctx:
            self.service.toggle_user_status(9999)
        self.assertEqual(ctx.exception.code, 4004)

    def test_list_users(self):
        users = self.service.list_users()
        self.assertEqual(len(users), 2)
        names = {user["username"] for user in users}
        self.assertEqual(names, {"admin", "alice"})

    def test_charts(self):
        charts = self.service.charts()
        self.assertEqual(charts["categories"][0]["name"], "面食")
        self.assertEqual(charts["categories"][0]["count"], 2)
        self.assertEqual(charts["categories"][0]["percent"], 100)

        top = charts["top_rated"]
        self.assertEqual(len(top), 1)  # 下架菜品不参与排行
        self.assertEqual(top[0]["name"], "牛肉粿条")
        self.assertEqual(top[0]["avg"], 4.5)

    def test_export_foods_rows(self):
        rows = self.service.export_foods()
        self.assertEqual(rows[0][:2], ["ID", "名称"])
        self.assertEqual(len(rows), 3)  # 表头 + 2 条美食
        statuses = {row[1]: row[-1] for row in rows[1:]}
        self.assertEqual(statuses["牛肉粿条"], "上架")
        self.assertEqual(statuses["下架面食"], "下架")

    def test_export_comments_rows(self):
        rows = self.service.export_comments()
        self.assertEqual(rows[0][:3], ["ID", "用户", "菜品"])
        self.assertEqual(len(rows), 3)  # 表头 + 2 条评论
        statuses = {row[3]: row[4] for row in rows[1:]}
        self.assertEqual(statuses["好吃"], "正常")
        self.assertEqual(statuses["广告内容"], "已隐藏")

    def test_list_comments_filter_keyword_and_status(self):
        self.assertEqual(
            [item["content"] for item in self.service.list_comments(keyword="广告")],
            ["广告内容"],
        )
        self.assertEqual(
            [item["content"] for item in self.service.list_comments(status="1")],
            ["好吃"],
        )
        by_user = self.service.list_comments(keyword="alice")
        self.assertEqual({item["content"] for item in by_user}, {"好吃", "广告内容"})
        self.assertEqual(self.service.list_comments(keyword="不存在"), [])

    def test_list_comments_includes_hidden_and_names(self):
        comments = self.service.list_comments()
        self.assertEqual(len(comments), 2)
        statuses = {c["content"]: c["status"] for c in comments}
        self.assertEqual(statuses["广告内容"], 0)
        self.assertEqual(comments[0]["username"], "alice")
        self.assertEqual(comments[0]["food_name"], "牛肉粿条")


if __name__ == "__main__":
    unittest.main()
