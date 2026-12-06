# -*- coding: utf-8 -*-
"""推荐模块接口：一键随机推荐与个性化推荐。"""
from flask import Blueprint, jsonify, request

from app import extensions
from app.api.deps import login_required
from app.repositories.favorite_repository import FavoriteRepository
from app.repositories.food_repository import FoodRepository
from app.repositories.history_repository import HistoryRepository
from app.repositories.rating_repository import RatingRepository
from app.services.personalized_service import PersonalizedService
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
    )


@recommend_bp.get("/recommend")
def recommend():
    """按可选标签随机推荐一条上架美食；无候选时返回 404。"""
    tag = request.args.get("tag") or None
    result = _build_service().random_one(tag=tag)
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
