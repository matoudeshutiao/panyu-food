# -*- coding: utf-8 -*-
"""用户数据访问层。"""
from sqlalchemy import func

from app.models import User
from app.repositories.base_repository import BaseRepository


class UserRepository(BaseRepository):
    """用户查询。"""

    def find_by_id(self, user_id):
        """按主键查询用户。"""
        return self.session.get(User, user_id)

    def find_by_username(self, username):
        """按用户名查询用户。"""
        return self.session.query(User).filter(User.username == username).first()

    def find_by_email(self, email):
        """按邮箱查询用户。"""
        return self.session.query(User).filter(User.email == email).first()

    def find_all(self):
        """全部用户，管理端列表用。"""
        return self.session.query(User).order_by(User.user_id.asc()).all()

    def count_all(self):
        """用户总数（管理端统计用）。"""
        return self.session.query(func.count(User.user_id)).scalar() or 0
