# -*- coding: utf-8 -*-
"""评论数据访问层。"""
from sqlalchemy import func

from app.models import Comment, Food, User
from app.repositories.base_repository import BaseRepository


class CommentRepository(BaseRepository):
    """评论查询与统计。"""

    def find_by_id(self, entity_id):
        return self.session.get(Comment, entity_id)

    def list_by_food(self, food_id, include_hidden=False, offset=0, limit=None):
        """按菜品分页查评论，默认只返回正常状态的评论。

        返回 (评论, 用户名) 元组列表，避免逐条再查用户名。
        """
        query = (
            self.session.query(Comment, User.username)
            .join(User, User.user_id == Comment.user_id)
            .filter(Comment.food_id == food_id)
        )
        if not include_hidden:
            query = query.filter(Comment.status == 1)
        query = query.order_by(Comment.comment_id.desc())
        if limit is not None:
            query = query.offset(offset).limit(limit)
        return query.all()

    def count_by_food(self, food_id, include_hidden=False):
        """某菜品的评论数。"""
        query = self.session.query(func.count(Comment.comment_id)).filter(
            Comment.food_id == food_id
        )
        if not include_hidden:
            query = query.filter(Comment.status == 1)
        return query.scalar() or 0

    def list_by_user(self, user_id):
        """某用户的全部评论（含被隐藏的），附带菜品名。"""
        return (
            self.session.query(Comment, Food.name)
            .join(Food, Food.food_id == Comment.food_id)
            .filter(Comment.user_id == user_id)
            .order_by(Comment.comment_id.desc())
            .all()
        )

    def list_all(self, include_hidden=True):
        """管理端：全部评论（可含已隐藏），附带用户名与菜品名。"""
        query = (
            self.session.query(Comment, User.username, Food.name)
            .join(User, User.user_id == Comment.user_id)
            .join(Food, Food.food_id == Comment.food_id)
        )
        if not include_hidden:
            query = query.filter(Comment.status == 1)
        return query.order_by(Comment.comment_id.desc()).all()

    def count_all(self):
        """评论总数。"""
        return self.session.query(func.count(Comment.comment_id)).scalar() or 0
