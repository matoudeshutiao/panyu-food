# -*- coding: utf-8 -*-
"""AI 美食助手：优先调用 OpenAI 兼容接口，未配置密钥或调用失败时回退到本地规则。"""
import json
import re
import urllib.error
import urllib.request

from app.services.preference_service import is_blocked

MAX_MESSAGE_LENGTH = 500
MAX_HISTORY_TURNS = 6
MAX_CONTEXT_FOODS = 20

# 规则版用的同义词 → 标签
TAG_SYNONYMS = {
    "清淡": ["清淡", "不辣", "养胃", "原味", "清汤"],
    "重口": ["重口", "重口味", "辣", "香辣", "麻辣", "重味"],
    "可素": ["可素", "素", "吃素", "素食"],
    "低卡": ["低卡", "减脂", "减肥", "健身", "控卡", "轻食"],
    "高蛋白": ["高蛋白", "蛋白质", "增肌"],
}

KEYWORDS = [
    "面", "粉", "米线", "肠粉", "饭", "粥", "馄饨", "水饺", "锅贴", "鸡", "牛", "猪", "鸭",
    "鱼", "虾", "蛋", "豆腐", "青菜", "蔬菜", "沙拉", "轻食", "甜品", "双皮奶", "酸奶",
    "水果", "豆浆", "早餐", "包子", "麻辣烫", "香锅", "烧腊", "叉烧", "咖喱", "烤",
]


class AiError(Exception):
    """AI 助手业务异常。"""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class AiService:
    """AI 美食助手服务。"""

    def __init__(
        self,
        food_repo,
        rating_repo,
        preference_repo=None,
        api_base="",
        api_key="",
        model="",
        timeout=30,
    ):
        self.food_repo = food_repo
        self.rating_repo = rating_repo
        self.preference_repo = preference_repo
        self.api_base = (api_base or "").rstrip("/")
        self.api_key = api_key or ""
        self.model = model or "deepseek-chat"
        self.timeout = timeout or 30

    def chat(self, message, history=None, user_id=None):
        """回答问题：优先大模型，失败或未配置时使用规则版。"""
        message = (message or "").strip()
        if not message:
            raise AiError(4001, "请输入你的问题")
        if len(message) > MAX_MESSAGE_LENGTH:
            raise AiError(4001, f"问题太长了，请控制在 {MAX_MESSAGE_LENGTH} 字以内")

        history = self._clean_history(history)
        prefs = self._preferences(user_id)
        foods = [food for food in self.food_repo.find_all_admin() if food.status == 1]
        score_map = self.rating_repo.avg_scores_for([food.food_id for food in foods])
        candidates = [
            (food, score_map.get(food.food_id, 0.0))
            for food in foods
            if not is_blocked(food, prefs)
        ]

        if self.api_key:
            try:
                answer = self._call_llm(message, history, self._context(message, candidates, prefs))
                if answer:
                    return {"answer": answer, "source": "ai", "foods": []}
            except Exception:
                # 网络/接口异常时静默回退到规则版，保证功能可用
                pass

        return self._rule_answer(message, candidates, prefs)

    # ---------- 大模型调用 ----------
    def _context(self, message, candidates, prefs):
        """为模型挑选菜单上下文：与问题相关的、用户喜欢的、评分高的优先。"""
        required = self._detect_tags(message)
        keywords = [word for word in KEYWORDS if word in message]
        like_tags = set(prefs.get("like_tags") or [])

        def score(item):
            food, avg = item
            names = {tag.name for tag in food.tags}
            value = avg
            value += 2 * len(names & required)
            if names & like_tags:
                value += 1.5
            if any(word in food.name for word in keywords):
                value += 2
            return value

        chosen = sorted(candidates, key=score, reverse=True)[:MAX_CONTEXT_FOODS]
        lines = []
        for food, avg in chosen:
            merchant = food.location.split("·")[-1].strip() if food.location else ""
            price = self._price_text(food)
            tags = "/".join(tag.name for tag in food.tags) or "无标签"
            lines.append(f"- {food.name}｜{price}｜{tags}｜评分{avg:.1f}｜{merchant}")
        return "\n".join(lines)

    def _call_llm(self, message, history, menu_text):
        system_prompt = (
            "你是「番禺食光」校园美食推荐系统的助手，面向暨南大学番禺校区学生。"
            "请只根据下面菜单中的菜品推荐，不要编造菜单之外的菜；"
            "用中文回答，先给 1-3 个推荐及理由，再附一句贴心建议，总字数不超过 150 字。\n"
            "菜单：\n" + menu_text
        )
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(history)
        messages.append({"role": "user", "content": message})
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.6,
            "max_tokens": 350,
        }
        request = urllib.request.Request(
            self.api_base + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
        return (body["choices"][0]["message"]["content"] or "").strip()

    # ---------- 本地规则版 ----------
    def _rule_answer(self, message, candidates, prefs):
        """不依赖大模型的本地推荐：按标签、价格、关键词、偏好打分。"""
        required = self._detect_tags(message)
        max_price = self._detect_max_price(message)
        min_price = self._detect_min_price(message)
        keywords = [word for word in KEYWORDS if word in message]
        like_tags = set(prefs.get("like_tags") or [])

        def in_price(avg_score_food):
            food, _ = avg_score_food
            low = float(food.price_min)
            high = float(food.price_max)
            if max_price is not None and low > max_price:
                return False
            if min_price is not None and high < min_price:
                return False
            return True

        pool = [item for item in candidates if in_price(item)]
        relaxed = False
        if required:
            strict = [item for item in pool if required <= {tag.name for tag in item[0].tags}]
            if strict:
                pool = strict
            elif pool:
                relaxed = True

        if not pool:
            return {
                "answer": "没有找到完全符合条件的美食，可以放宽一下价格或口味再试试～",
                "source": "rule",
                "foods": [],
            }

        def score(item):
            food, avg = item
            names = {tag.name for tag in food.tags}
            value = avg * 0.5
            value += 4 * len(names & required)
            if names & like_tags:
                value += 3
            if any(word in food.name for word in keywords):
                value += 2
            return value

        picks = sorted(pool, key=score, reverse=True)[:3]
        described = list(required)
        if max_price is not None:
            described.append(f"{self._num(max_price)}元以内")
        if min_price is not None:
            described.append(f"{self._num(min_price)}元以上")
        lead = "按你的要求（{}），给你推荐：".format("、".join(described)) if described else "给你推荐这几样："
        if relaxed and required:
            lead = "没找到严格满足「{}」的，给你推荐附近的几样：".format("、".join(required))

        lines = [lead]
        for index, (food, avg) in enumerate(picks, start=1):
            tags = "/".join(tag.name for tag in food.tags) or "暂无标签"
            rating = f"评分 {avg:.1f}" if avg else "暂无评分"
            lines.append(f"{index}. {food.name}（{self._price_text(food)}，{tags}，{rating}）")
        lines.append("想换个口味或调整预算，直接告诉我。")

        return {
            "answer": "\n".join(lines),
            "source": "rule",
            "foods": [
                {
                    "food_id": food.food_id,
                    "name": food.name,
                    "price_min": float(food.price_min),
                    "price_max": float(food.price_max),
                    "tags": [tag.name for tag in food.tags],
                    "avg_rating": avg,
                }
                for food, avg in picks
            ],
        }

    # ---------- 辅助 ----------
    def _preferences(self, user_id):
        empty = {"vegan": False, "avoid_tags": [], "like_tags": []}
        if user_id is None or self.preference_repo is None:
            return empty
        row = self.preference_repo.find_by_user_id(user_id)
        if row is None:
            return empty
        return {
            "vegan": bool(row.vegan),
            "avoid_tags": [name for name in (row.avoid_tags or "").split(";") if name],
            "like_tags": [name for name in (row.like_tags or "").split(";") if name],
        }

    @staticmethod
    def _clean_history(history):
        """只保留最近几轮合法的 user/assistant 对话。"""
        clean = []
        if not isinstance(history, list):
            return clean
        for item in history[-MAX_HISTORY_TURNS:]:
            if not isinstance(item, dict):
                continue
            role = item.get("role")
            content = str(item.get("content") or "").strip()[:MAX_MESSAGE_LENGTH]
            if role in ("user", "assistant") and content:
                clean.append({"role": role, "content": content})
        return clean

    @staticmethod
    def _detect_tags(message):
        detected = set()
        # 「不辣/不要辣」里的“辣”不能被识别为想吃重口
        cleaned = re.sub(r"不辣|不要辣|不吃辣|别太辣|别辣", "", message)
        for tag, words in TAG_SYNONYMS.items():
            text = cleaned if tag == "重口" else message
            if any(word in text for word in words):
                detected.add(tag)
        return detected

    @staticmethod
    def _detect_max_price(message):
        if not re.search(r"以内|以下|不超过|最多|封顶|预算\s*\d", message):
            return None
        match = re.search(r"(\d+(?:\.\d+)?)\s*(?:元|块|rmb|¥|块钱)?", message)
        return float(match.group(1)) if match else None

    @staticmethod
    def _detect_min_price(message):
        if not re.search(r"以上|起步|至少", message):
            return None
        match = re.search(r"(\d+(?:\.\d+)?)\s*(?:元|块|rmb|¥|块钱)?", message)
        return float(match.group(1)) if match else None

    @staticmethod
    def _num(value):
        return "%g" % value

    @classmethod
    def _price_text(cls, food):
        low = cls._num(float(food.price_min))
        high = cls._num(float(food.price_max))
        return f"¥{low}" if low == high else f"¥{low}-{high}"
