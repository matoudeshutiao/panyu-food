# -*- coding: utf-8 -*-
"""浏览历史接口。"""
from flask import Blueprint, jsonify, request

from app import extensions
from app.api.deps import login_required
from app.repositories.food_repository import FoodRepository
from app.repositories.history_repository import HistoryRepository
from app.repositories.rating_repository import RatingRepository
from app.services.history_service import HistoryError, HistoryService

history_bp = Blueprint("history", __name__, url_prefix="/api")


def _build_service():
    """按请求创建浏览历史服务。"""
    session = extensions.db_session()
    return HistoryService(
        FoodRepository(session), RatingRepository(session), HistoryRepository(session)
    )


def _error_response(error):
    status = 404 if error.code == 4004 else 400
    return jsonify({"code": error.code, "message": error.message, "data": None}), status


@history_bp.post("/foods/<int:food_id>/history")
@login_required
def record_history(food_id):
    """记录浏览，需要登录。"""
    try:
        data = _build_service().record(request.user_id, food_id)
    except HistoryError as error:
        return _error_response(error)
    return jsonify({"code": 0, "message": "ok", "data": data}), 201


@history_bp.get("/user/history")
@login_required
def list_history():
    """最近浏览列表，需要登录。"""
    data = _build_service().list_history(request.user_id)
    return jsonify({"code": 0, "message": "ok", "data": data})


@history_bp.delete("/user/history")
@login_required
def clear_history():
    """清空浏览记录，需要登录。"""
    _build_service().clear(request.user_id)
    return jsonify({"code": 0, "message": "ok", "data": None})
