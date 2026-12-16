# -*- coding: utf-8 -*-
"""评分评论模块接口。"""
from flask import Blueprint, jsonify, request

from app import extensions
from app.api.deps import login_required
from app.repositories.comment_repository import CommentRepository
from app.repositories.food_repository import FoodRepository
from app.repositories.rating_repository import RatingRepository
from app.repositories.user_repository import UserRepository
from app.services.comment_service import CommentError, CommentService

comment_bp = Blueprint("comment", __name__, url_prefix="/api")

# 业务错误码 → HTTP 状态码
ERROR_STATUS = {2001: 400, 2002: 404, 2003: 404, 2004: 403, 2005: 400}


def _build_service():
    """按请求创建评分评论服务。"""
    session = extensions.db_session()
    return CommentService(
        FoodRepository(session),
        RatingRepository(session),
        CommentRepository(session),
        UserRepository(session),
    )


def _error_response(error):
    """把业务异常转换为统一响应。"""
    status = ERROR_STATUS.get(error.code, 400)
    return jsonify({"code": error.code, "message": error.message, "data": None}), status


@comment_bp.post("/foods/<int:food_id>/rating")
@login_required
def submit_rating(food_id):
    """提交评分（1-5 星），需要登录。"""
    payload = request.get_json(silent=True) or {}
    try:
        data = _build_service().submit_rating(
            request.user_id, food_id, payload.get("score")
        )
    except CommentError as error:
        return _error_response(error)
    return jsonify({"code": 0, "message": "ok", "data": data})


@comment_bp.get("/foods/<int:food_id>/comments")
def list_comments(food_id):
    """菜品评论分页列表（只返回正常状态）。"""
    page = request.args.get("page", 1, type=int)
    size = request.args.get("size", 10, type=int)
    data = _build_service().list_comments(food_id, page=page, size=size)
    return jsonify({"code": 0, "message": "ok", "data": data})


@comment_bp.get("/user/comments")
@login_required
def list_my_comments():
    """当前用户发表过的评论列表，需要登录。"""
    data = _build_service().list_my_comments(request.user_id)
    return jsonify({"code": 0, "message": "ok", "data": data})


@comment_bp.post("/foods/<int:food_id>/comments")
@login_required
def add_comment(food_id):
    """发表评论，需要登录。"""
    payload = request.get_json(silent=True) or {}
    try:
        comment = _build_service().add_comment(
            request.user_id, food_id, payload.get("content")
        )
    except CommentError as error:
        return _error_response(error)
    return jsonify({"code": 0, "message": "ok", "data": comment}), 201


@comment_bp.delete("/comments/<int:comment_id>")
@login_required
def delete_comment(comment_id):
    """删除评论：本人或管理员。"""
    try:
        _build_service().delete_comment(
            request.user_id, request.user_role, comment_id
        )
    except CommentError as error:
        return _error_response(error)
    return jsonify({"code": 0, "message": "ok", "data": None})
