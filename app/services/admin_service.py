# -*- coding: utf-8 -*-
"""管理端业务逻辑：数据统计、美食上下架、评论治理。"""


class AdminError(Exception):
    """管理端业务异常，携带对外错误码。"""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class AdminService:
    """管理员操作用的服务。"""

    def __init__(self, food_repo, user_repo, comment_repo):
        self.food_repo = food_repo
        self.user_repo = user_repo
        self.comment_repo = comment_repo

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

    def list_foods(self):
        """全部美食（含下架），供管理表格展示。"""
        return [
            {
                "food_id": food.food_id,
                "name": food.name,
                "category": food.category.name if food.category else "—",
                "price_min": float(food.price_min),
                "price_max": float(food.price_max),
                "status": food.status,
            }
            for food in self.food_repo.find_all_admin()
        ]

    def toggle_food(self, food_id):
        """上架 / 下架切换。"""
        food = self.food_repo.find_by_id(food_id)
        if food is None:
            raise AdminError(4004, "美食不存在")
        food.status = 0 if food.status == 1 else 1
        self.food_repo.save(food)
        return {"food_id": food_id, "status": food.status}

    def list_comments(self):
        """全部评论（含已隐藏），附带用户名与菜品名。"""
        return [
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
            for comment, username, food_name in self.comment_repo.list_all()
        ]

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
