# -*- coding: utf-8 -*-
"""管理端业务逻辑：数据统计、美食增改上下架、评论治理。"""
from app.models import Food

MAX_TEXT_LENGTHS = {
    "taste": (50, "口味"),
    "business_hours": (100, "营业时间"),
    "location": (200, "位置"),
    "description": (500, "简介"),
}


class AdminError(Exception):
    """管理端业务异常，携带对外错误码。"""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class AdminService:
    """管理员操作用的服务。"""

    def __init__(self, food_repo, user_repo, comment_repo, rating_repo=None):
        self.food_repo = food_repo
        self.user_repo = user_repo
        self.comment_repo = comment_repo
        self.rating_repo = rating_repo

    def overview(self):
        """首页统计。"""
        foods = self.food_repo.find_all_admin()
        comments = self.comment_repo.list_all()
        return {
            "food_total": len(foods),
            "food_online": sum(1 for food in foods if food.status == 1),
            "user_total": self.user_repo.count_all(),
            "comment_total": len(comments),
            "comment_hidden": sum(
                1 for comment, _, _ in comments if comment.status == 0
            ),
        }

    def list_foods(self, keyword=None, status=None):
        """美食列表（含下架），支持按菜名关键词与上架状态筛选。"""
        keyword = (keyword or "").strip().lower()
        target_status = str(status) if status not in (None, "") else None
        result = []
        for food in self.food_repo.find_all_admin():
            if keyword and keyword not in food.name.lower():
                continue
            if target_status is not None and str(food.status) != target_status:
                continue
            result.append(
                {
                    "food_id": food.food_id,
                    "name": food.name,
                    "category": food.category.name if food.category else "—",
                    "price_min": float(food.price_min),
                    "price_max": float(food.price_max),
                    "status": food.status,
                }
            )
        return result

    def toggle_food(self, food_id):
        """上架 / 下架切换。"""
        food = self.food_repo.find_by_id(food_id)
        if food is None:
            raise AdminError(4004, "美食不存在")
        food.status = 0 if food.status == 1 else 1
        self.food_repo.save(food)
        return {"food_id": food_id, "status": food.status}

    def list_categories(self):
        """表单用的分类选项。"""
        return [
            {"category_id": c.category_id, "name": c.name}
            for c in self.food_repo.find_all_categories()
        ]

    def list_tags(self):
        """表单用的标签选项。"""
        return [
            {"tag_id": t.tag_id, "name": t.name}
            for t in self.food_repo.find_all_tags()
        ]

    def get_food_form(self, food_id):
        """编辑页回填数据。"""
        food = self.food_repo.find_by_id(food_id)
        if food is None:
            raise AdminError(4004, "美食不存在")
        return {
            "food_id": food.food_id,
            "name": food.name,
            "category_id": food.category_id,
            "price_min": float(food.price_min),
            "price_max": float(food.price_max),
            "taste": food.taste or "",
            "business_hours": food.business_hours or "",
            "location": food.location or "",
            "distance": float(food.distance) if food.distance is not None else "",
            "description": food.description or "",
            "tag_ids": [tag.tag_id for tag in food.tags],
        }

    def create_food(self, data):
        """新增美食，校验通过后入库。"""
        payload = self._validate_food(data)
        food = Food(**payload)
        self.food_repo.save(food)
        return {"food_id": food.food_id}

    def update_food(self, food_id, data):
        """编辑美食，校验通过后更新。"""
        food = self.food_repo.find_by_id(food_id)
        if food is None:
            raise AdminError(4004, "美食不存在")

        payload = self._validate_food(data)
        payload.pop("status", None)  # 编辑不改变上下架状态
        for key, value in payload.items():
            if key == "tags":
                food.tags = value
            else:
                setattr(food, key, value)
        self.food_repo.save(food)
        return {"food_id": food_id}

    def _validate_food(self, data):
        """校验并归一化美食表单数据。"""
        name = (data.get("name") or "").strip()
        if not name or len(name) > 100:
            raise AdminError(4002, "美食名称不能为空且不超过 100 字")

        try:
            category_id = int(data.get("category_id"))
        except (TypeError, ValueError):
            raise AdminError(4002, "请选择分类")
        categories = {c.category_id for c in self.food_repo.find_all_categories()}
        if category_id not in categories:
            raise AdminError(4002, "分类不存在")

        price_min = self._parse_price(data.get("price_min"), "最低价")
        price_max = self._parse_price(data.get("price_max"), "最高价")
        if price_min <= 0 or price_max <= 0:
            raise AdminError(4002, "价格必须大于 0")
        if price_max < price_min:
            raise AdminError(4002, "最高价不能低于最低价")

        distance = None
        raw_distance = (str(data.get("distance") or "")).strip()
        if raw_distance:
            try:
                distance = float(raw_distance)
            except ValueError:
                raise AdminError(4002, "距离必须是数字")
            if distance < 0:
                raise AdminError(4002, "距离不能为负数")

        texts = {}
        for field, (limit, label) in MAX_TEXT_LENGTHS.items():
            value = (data.get(field) or "").strip()
            if len(value) > limit:
                raise AdminError(4002, f"{label}不能超过 {limit} 个字符")
            texts[field] = value or None

        tag_ids = set()
        for raw_id in data.get("tag_ids") or []:
            try:
                tag_ids.add(int(raw_id))
            except (TypeError, ValueError):
                raise AdminError(4002, "标签参数不合法")
        tag_map = {t.tag_id: t for t in self.food_repo.find_all_tags()}
        if not tag_ids.issubset(tag_map.keys()):
            raise AdminError(4002, "标签不存在")

        return {
            "name": name,
            "category_id": category_id,
            "price_min": price_min,
            "price_max": price_max,
            "distance": distance,
            "tags": [tag_map[tag_id] for tag_id in sorted(tag_ids)],
            "status": 1,
            **texts,
        }

    @staticmethod
    def _parse_price(value, label):
        try:
            return float(value)
        except (TypeError, ValueError):
            raise AdminError(4002, f"{label}必须是数字")

    def list_users(self, keyword=None, role=None):
        """用户列表，支持按用户名/邮箱关键词与角色筛选。"""
        keyword = (keyword or "").strip().lower()
        target_role = str(role) if role not in (None, "") else None
        result = []
        for user in self.user_repo.find_all():
            if keyword and keyword not in (user.username or "").lower() and keyword not in (user.email or "").lower():
                continue
            if target_role is not None and str(user.role) != target_role:
                continue
            result.append(
                {
                    "user_id": user.user_id,
                    "username": user.username,
                    "email": user.email or "",
                    "role": user.role,
                    "status": user.status,
                }
            )
        return result

    def toggle_user_status(self, user_id):
        """禁用 / 启用普通用户；管理员账号不允许禁用。"""
        user = self.user_repo.find_by_id(user_id)
        if user is None:
            raise AdminError(4004, "用户不存在")
        if user.role == 1:
            raise AdminError(4005, "不能禁用管理员账号")
        user.status = 0 if user.status == 1 else 1
        self.user_repo.save(user)
        return {"user_id": user_id, "status": user.status}

    def charts(self):
        """管理端图表数据：分类分布与评分排行（百分比用于画条形图）。"""
        foods = self.food_repo.find_all_admin()

        counts = {}
        for food in foods:
            name = food.category.name if food.category else "未分类"
            counts[name] = counts.get(name, 0) + 1
        max_count = max(counts.values()) if counts else 1
        categories = [
            {
                "name": name,
                "count": count,
                "percent": round(count * 100 / max_count),
            }
            for name, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        ]

        top_rated = []
        if self.rating_repo is not None:
            online = [food for food in foods if food.status == 1]
            score_map = self.rating_repo.avg_scores_for(
                [food.food_id for food in online]
            )
            rated = [
                (score_map.get(food.food_id, 0.0), food)
                for food in online
                if score_map.get(food.food_id, 0.0) > 0
            ]
            rated.sort(key=lambda item: (-item[0], item[1].food_id))
            top_rated = [
                {"name": food.name, "avg": score, "percent": round(score * 20)}
                for score, food in rated[:5]
            ]

        return {"categories": categories, "top_rated": top_rated}

    def export_foods(self):
        """导出美食表：二维列表，第一行为表头。"""
        rows = [
            ["ID", "名称", "分类", "最低价", "最高价", "口味", "营业时间", "位置", "距离（米）", "状态"]
        ]
        for food in self.food_repo.find_all_admin():
            rows.append(
                [
                    food.food_id,
                    food.name,
                    food.category.name if food.category else "",
                    float(food.price_min),
                    float(food.price_max),
                    food.taste or "",
                    food.business_hours or "",
                    food.location or "",
                    float(food.distance) if food.distance is not None else "",
                    "上架" if food.status == 1 else "下架",
                ]
            )
        return rows

    def export_comments(self):
        """导出评论表：二维列表，第一行为表头（含已隐藏评论）。"""
        rows = [["ID", "用户", "菜品", "内容", "状态", "时间"]]
        for comment, username, food_name in self.comment_repo.list_all():
            rows.append(
                [
                    comment.comment_id,
                    username,
                    food_name,
                    comment.content,
                    "正常" if comment.status == 1 else "已隐藏",
                    comment.created_at.strftime("%Y-%m-%d %H:%M")
                    if comment.created_at
                    else "",
                ]
            )
        return rows

    def list_comments(self, keyword=None, status=None):
        """评论列表（含已隐藏），支持按内容/用户/菜品关键词与状态筛选。"""
        keyword = (keyword or "").strip().lower()
        target_status = str(status) if status not in (None, "") else None
        result = []
        for comment, username, food_name in self.comment_repo.list_all():
            if keyword and not (
                keyword in comment.content.lower()
                or keyword in (username or "").lower()
                or keyword in (food_name or "").lower()
            ):
                continue
            if target_status is not None and str(comment.status) != target_status:
                continue
            result.append(
                {
                    "comment_id": comment.comment_id,
                    "username": username,
                    "food_name": food_name,
                    "content": comment.content,
                    "status": comment.status,
                    "created_at": comment.created_at.strftime("%Y-%m-%d %H:%M")
                    if comment.created_at
                    else None,
                }
            )
        return result

    def set_comment_status(self, comment_id, status):
        """隐藏（0）或恢复（1）评论。"""
        try:
            status = int(status)
        except (TypeError, ValueError):
            raise AdminError(4001, "评论状态只能是 0 或 1")
        if status not in (0, 1):
            raise AdminError(4001, "评论状态只能是 0 或 1")

        comment = self.comment_repo.find_by_id(comment_id)
        if comment is None:
            raise AdminError(4004, "评论不存在")
        comment.status = status
        self.comment_repo.save(comment)
        return {"comment_id": comment_id, "status": status}

    def delete_comment(self, comment_id):
        """管理员删除评论。"""
        comment = self.comment_repo.find_by_id(comment_id)
        if comment is None:
            raise AdminError(4004, "评论不存在")
        self.comment_repo.delete(comment)
