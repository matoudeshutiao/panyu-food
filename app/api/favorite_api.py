# -*- coding: utf-8 -*-
"""收藏模块接口。"""
from flask import Blueprint, jsonify, request

from app import extensions
from app.api.deps import login_required
from app.repositories.favorite_repository import FavoriteRepository
from app.repositories.food_repository import FoodRepository
from app.repositories.rating_repository import RatingRepository
from app.services.favorite_service import FavoriteError, FavoriteService

favorite_bp = Blueprint("favorite", __name__, url_prefix="/api")

ERROR_STATUS = {3002: 404, 3003: 404}


def _build_service():
    """按请求创建收藏服务。"""
    session = extensions.db_session()
    return FavoriteService(
        FoodRepository(session), RatingRepository(session), FavoriteRepository(session)
    )


def _error_response(error):
    """把业务异常转换为统一响应。"""
    status = ERROR_STATUS.get(error.code, 400)
    return jsonify({"code": error.code, "message": error.message, "data": None}), status


@favorite_bp.post("/foods/<int:food_id>/favorite")
@login_required
def add_favorite(food_id):
    """收藏美食，需要登录。"""
    try:
        data = _build_service().add(request.user_id, food_id)
    except FavoriteError as error:
        return _error_response(error)
    return jsonify({"code": 0, "message": "ok", "data": data}), 201


@favorite_bp.delete("/foods/<int:food_id>/favorite")
@login_required
def remove_favorite(food_id):
    """取消收藏，需要登录。"""
    try:
        data = _build_service().remove(request.user_id, food_id)
    except FavoriteError as error:
        return _error_response(error)
    return jsonify({"code": 0, "message": "ok", "data": data})


@favorite_bp.get("/user/favorites")
@login_required
def list_favorites():
    """我的收藏列表，需要登录。"""
    data = _build_service().list_favorites(request.user_id)
    return jsonify({"code": 0, "message": "ok", "data": data})
