# -*- coding: utf-8 -*-
"""AI 美食助手接口测试：规则回退、价格/口味解析、偏好过滤、大模型调用（mock）。"""
import os
import shutil
import tempfile
import unittest
from unittest.mock import patch

from app import create_app, extensions
from app.extensions import reset_engine
from app.models import Category, Food, Rating, Tag


class AiApiTest(unittest.TestCase):
    """使用临时数据库启动应用，通过 test_client 调接口。"""

    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.mkdtemp()
        db_path = os.path.join(cls.tmpdir, "ai_test.db").replace("\\", "/")
        uri = f"sqlite:///{db_path}"
        reset_engine(uri)

        class TestConfig:
            SQLALCHEMY_DATABASE_URI = uri
            SQLALCHEMY_ECHO = False
            AI_API_KEY = ""
            AI_API_BASE = "https://example.invalid/v1"
            AI_MODEL = "test-model"

        cls.app = create_app(TestConfig)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        cls._seed()

    @classmethod
    def tearDownClass(cls):
        extensions.db_session.remove()
        shutil.rmtree(cls.tmpdir, ignore_errors=True)

    @classmethod
    def _seed(cls):
        session = extensions.db_session()
        try:
            category = Category(name="粉面")
            light = Tag(name="清淡", type="口味")
            heavy = Tag(name="重口", type="口味")
            vegan = Tag(name="可素", type="饮食")
            lowcal = Tag(name="低卡", type="热量")
            protein = Tag(name="高蛋白", type="营养")
            session.add_all([category, light, heavy, vegan, lowcal, protein])
            session.flush()

            def add_food(name, price, tags):
                food = Food(
                    name=name,
                    category_id=category.category_id,
                    price_min=price,
                    price_max=price,
                    location="春晖园 · 测试档口",
                    status=1,
                )
                food.tags = tags
                session.add(food)
                session.flush()
                return food

            noodle = add_food("清汤面", 8, [light, vegan, lowcal])
            add_food("麻辣拌面", 15, [heavy])
            add_food("鸡胸轻食", 18, [lowcal, protein])
            rice = add_food("番茄鸡蛋饭", 12, [light, vegan, protein])
            session.add_all([
                Rating(user_id=99, food_id=noodle.food_id, score=5),
                Rating(user_id=98, food_id=noodle.food_id, score=4),
                Rating(user_id=99, food_id=rice.food_id, score=4),
            ])
            session.commit()
        finally:
            session.close()

    def _chat(self, message, headers=None):
        return self.client.post(
            "/api/ai/chat", json={"message": message}, headers=headers or {}
        )

    def test_empty_message_rejected(self):
        resp = self._chat("   ")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json()["code"], 4001)

    def test_too_long_message_rejected(self):
        resp = self._chat("字" * 501)
        self.assertEqual(resp.status_code, 400)

    def test_rule_price_and_taste(self):
        data = self._chat("10元以内清淡的").get_json()["data"]
        self.assertEqual(data["source"], "rule")
        names = [item["name"] for item in data["foods"]]
        self.assertEqual(names, ["清汤面"])
        self.assertIn("清汤面", data["answer"])

    def test_negated_spicy_is_not_heavy(self):
        data = self._chat("不辣的").get_json()["data"]
        names = [item["name"] for item in data["foods"]]
        self.assertIn("清汤面", names)
        self.assertNotIn("麻辣拌面", names)

    def test_no_match(self):
        data = self._chat("5元以内").get_json()["data"]
        self.assertEqual(data["foods"], [])
        self.assertIn("没有找到", data["answer"])

    def test_ai_path_used_when_key_configured(self):
        old_key = self.app.config.get("AI_API_KEY")
        self.app.config["AI_API_KEY"] = "sk-test"
        try:
            with patch(
                "app.services.ai_service.AiService._call_llm",
                return_value="推荐你试试清汤面，清淡又实惠。",
            ) as mocked:
                resp = self._chat("今天吃什么")
            data = resp.get_json()["data"]
            self.assertEqual(data["source"], "ai")
            self.assertIn("清汤面", data["answer"])
            mocked.assert_called_once()
        finally:
            self.app.config["AI_API_KEY"] = old_key

    def test_llm_failure_falls_back_to_rule(self):
        old_key = self.app.config.get("AI_API_KEY")
        self.app.config["AI_API_KEY"] = "sk-test"
        try:
            with patch(
                "app.services.ai_service.AiService._call_llm",
                side_effect=RuntimeError("network down"),
            ):
                data = self._chat("清淡的").get_json()["data"]
            self.assertEqual(data["source"], "rule")
            self.assertTrue(data["foods"])
        finally:
            self.app.config["AI_API_KEY"] = old_key

    def test_logged_in_preference_filters_food(self):
        self.client.post(
            "/api/auth/register", json={"username": "aiuser", "password": "123456"}
        )
        token = self.client.post(
            "/api/auth/login", json={"username": "aiuser", "password": "123456"}
        ).get_json()["data"]["token"]
        headers = {"Authorization": f"Bearer {token}"}
        self.client.put(
            "/api/user/preferences",
            json={"vegan": False, "avoid_tags": ["清淡"], "like_tags": []},
            headers=headers,
        )
        data = self._chat("清淡的", headers=headers).get_json()["data"]
        names = [item["name"] for item in data["foods"]]
        self.assertNotIn("清汤面", names)
        self.assertNotIn("番茄鸡蛋饭", names)

    def test_home_has_ai_widget(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn('id="ai-fab"', html)
        self.assertIn('id="ai-panel"', html)


if __name__ == "__main__":
    unittest.main()
