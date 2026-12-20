# -*- coding: utf-8 -*-
"""用户饮食偏好接口。"""
from flask import Blueprint, jsonify, request

from app import extensions
from app.api.deps import login_required
from app.repositories.food_repository import FoodRepository
from app.repositories.preference_repository import PreferenceRepository
from app.services.preference_service import PreferenceError, PreferenceService

preference_bp = Blueprint("preference", __name__, url_prefix="/api")


def _build_service():
    """按请求创建偏好服务。"""
    session = extensions.db_session()
    return PreferenceService(PreferenceRepository(session), FoodRepository(session))


@preference_bp.get("/user/preferences")
@login_required
def get_preferences():
    """读取当前用户的饮食偏好。"""
    return jsonify({"code": 0, "message": "ok", "data": _build_service().get(request.user_id)})


@preference_bp.put("/user/preferences")
@login_required
def update_preferences():
    """保存饮食偏好：{vegan: bool, avoid_tags: [标签名], like_tags: [标签名]}。"""
    payload = request.get_json(silent=True) or {}
    avoid_tags = payload.get("avoid_tags") or []
    like_tags = payload.get("like_tags") or []
    if not isinstance(avoid_tags, list) or not isinstance(like_tags, list):
        return (
            jsonify({"code": 4002, "message": "avoid_tags / like_tags 必须是数组", "data": None}),
            400,
        )
    try:
        data = _build_service().update(
            request.user_id, payload.get("vegan", False), avoid_tags, like_tags
        )
    except PreferenceError as error:
        return jsonify({"code": error.code, "message": error.message, "data": None}), 400
    return jsonify({"code": 0, "message": "ok", "data": data})
