# -*- coding: utf-8 -*-
"""美食模块 RESTful 接口。"""
from flask import Blueprint, jsonify, request

from app import extensions
from app.repositories.food_repository import FoodRepository
from app.repositories.rating_repository import RatingRepository
from app.services.food_service import FoodService

food_bp = Blueprint("food", __name__, url_prefix="/api")


def _build_service():
    """按请求创建服务实例（统一放在这里，便于后续接入依赖注入）。"""
    session = extensions.db_session()
    return FoodService(FoodRepository(session), RatingRepository(session))


@food_bp.get("/foods")
def list_foods():
    """美食列表：支持分页、分类、标签、关键词、价格区间与排序。"""
    args = request.args
    result = _build_service().list_foods(
        page=args.get("page", 1),
        size=args.get("size", 10),
        category_id=args.get("category", type=int),
        tag=args.get("tag"),
        keyword=args.get("keyword"),
        price_min=args.get("price_min", type=float),
        price_max=args.get("price_max", type=float),
        sort=args.get("sort"),
    )
    return jsonify({"code": 0, "message": "ok", "data": result})


@food_bp.get("/foods/<int:food_id>")
def get_food_detail(food_id):
    """美食详情：含分类、标签、营业时间与评分统计。"""
    detail = _build_service().get_detail(food_id)
    if detail is None:
        return jsonify({"code": 4004, "message": "美食不存在或已下架"}), 404
    return jsonify({"code": 0, "message": "ok", "data": detail})


@food_bp.get("/categories")
def list_categories():
    """分类列表。"""
    return jsonify({"code": 0, "message": "ok", "data": _build_service().list_categories()})


@food_bp.get("/tags")
def list_tags():
    """健康标签列表。"""
    return jsonify({"code": 0, "message": "ok", "data": _build_service().list_tags()})
