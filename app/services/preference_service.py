# -*- coding: utf-8 -*-
"""用户饮食偏好：素食开关、忌口标签与喜欢的标签，用于个性化推荐。"""
from app.models import UserPreference

VEGAN_TAG = "可素"


class PreferenceError(Exception):
    """偏好业务异常，携带对外错误码。"""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def is_blocked(food, prefs):
    """按偏好判断菜品是否应被过滤（素食/忌口）。"""
    names = {tag.name for tag in food.tags}
    if prefs.get("vegan") and VEGAN_TAG not in names:
        return True
    return bool(names & set(prefs.get("avoid_tags") or []))


class PreferenceService:
    """偏好读写与校验。"""

    def __init__(self, preference_repo, food_repo):
        self.preference_repo = preference_repo
        self.food_repo = food_repo

    def get(self, user_id):
        """读取偏好，没有记录时返回默认值。"""
        row = self.preference_repo.find_by_user_id(user_id)
        return {
            "vegan": bool(row.vegan) if row else False,
            "avoid_tags": self._split(row.avoid_tags) if row else [],
            "like_tags": self._split(row.like_tags) if row else [],
        }

    def update(self, user_id, vegan, avoid_tags, like_tags=None):
        """保存偏好，未知标签会被拒绝。"""
        avoid = self._clean(avoid_tags)
        like = self._clean(like_tags)

        known = {tag.name for tag in self.food_repo.find_all_tags()}
        unknown = [name for name in avoid + like if name not in known]
        if unknown:
            raise PreferenceError(4002, "未知的标签：" + "、".join(unknown))

        row = self.preference_repo.find_by_user_id(user_id)
        if row is None:
            row = UserPreference(user_id=user_id)
        row.vegan = 1 if vegan else 0
        row.avoid_tags = ";".join(avoid) or None
        row.like_tags = ";".join(like) or None
        self.preference_repo.save(row)
        return self.get(user_id)

    @staticmethod
    def _clean(values):
        clean = []
        for raw in values or []:
            name = (raw or "").strip()
            if name and name not in clean:
                clean.append(name)
        return clean

    @staticmethod
    def _split(value):
        return [name for name in (value or "").split(";") if name]
