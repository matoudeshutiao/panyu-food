# -*- coding: utf-8 -*-
"""用户偏好数据访问层。"""
from app.models import UserPreference
from app.repositories.base_repository import BaseRepository


class PreferenceRepository(BaseRepository):
    """用户偏好的读写。"""

    def find_by_id(self, entity_id):
        return self.session.get(UserPreference, entity_id)

    def find_by_user_id(self, user_id):
        """按用户查偏好，没有则返回 None。"""
        return self.session.get(UserPreference, user_id)
