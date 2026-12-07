# -*- coding: utf-8 -*-
"""推荐模块接口：一键随机推荐与个性化推荐。"""
from flask import Blueprint, jsonify, request

from app import extensions
from app.api.deps import extract_token, login_required
from app.services.token_service import decode_token
from app.repositories.favorite_repository import FavoriteRepository
from app.repositories.food_repository import FoodRepository
from app.repositories.history_repository import HistoryRepository
from app.repositories.preference_repository import PreferenceRepository
from app.repositories.rating_repository import RatingRepository
from app.services.personalized_service import PersonalizedService
from app.services.preference_service import PreferenceService
from app.services.recommend_service import RecommendService

recommend_bp = Blueprint("recommend", __name__, url_prefix="/api")


def _build_service():
    """按请求创建推荐服务。"""
    session = extensions.db_session()
    return RecommendService(FoodRepository(session), RatingRepository(session))


def _build_personalized_service():
    """按请求创建个性化推荐服务。"""
    session = extensions.db_session()
    return PersonalizedService(
        FoodRepository(session),
        RatingRepository(session),
        FavoriteRepository(session),
        HistoryRepository(session),
        PreferenceRepository(session),
    )


def _build_preference_service():
    """按请求创建偏好服务（用于过滤随机推荐）。"""
    session = extensions.db_session()
    return PreferenceService(PreferenceRepository(session), FoodRepository(session))


@recommend_bp.get("/recommend")
def recommend():
    """按可选标签随机推荐一条上架美食；无候选时返回 404。

    未登录用户不应用偏好；登录用户按素食/忌口过滤候选。
    """
    tag = request.args.get("tag") or None
    exclude_tags, require_tags = [], []
    # 浏览器页面不带头部令牌，回退到登录 Cookie，便于页面按钮也应用偏好
    token_payload = decode_token(extract_token() or request.cookies.get("token"))
    if token_payload:
        prefs = _build_preference_service().get(token_payload["user_id"])
        exclude_tags = prefs["avoid_tags"]
        if prefs["vegan"]:
            require_tags = ["可素"]
    result = _build_service().random_one(
        tag=tag, exclude_tags=exclude_tags, require_tags=require_tags
    )
    if result is None:
        return jsonify({"code": 4004, "message": "暂无符合条件的推荐", "data": None}), 404
    return jsonify({"code": 0, "message": "ok", "data": result})


@recommend_bp.get("/recommend/personalized")
@login_required
def personalized():
    """个性化推荐：根据收藏、评分与浏览历史排序，需登录。"""
    limit = request.args.get("limit", 6, type=int)
    limit = min(max(1, limit), 20)
    data = _build_personalized_service().recommend(request.user_id, limit)
    return jsonify({"code": 0, "message": "ok", "data": data})
