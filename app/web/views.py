# -*- coding: utf-8 -*-
"""表现层：服务端渲染的页面路由。

页面直接调用业务层获取数据，与接口层共用同一套 Service。
"""
from urllib.parse import urlencode

from flask import Blueprint, abort, render_template, request

from app.extensions import db_session
from app.repositories.food_repository import FoodRepository
from app.repositories.rating_repository import RatingRepository
from app.services.food_service import FoodService

web_bp = Blueprint("web", __name__)

PAGE_SIZE = 12


def _build_service():
    """按请求创建服务实例。"""
    session = db_session()
    return FoodService(FoodRepository(session), RatingRepository(session))


def _positive_int(name):
    """读取正整数查询参数，非法或缺失返回 None。"""
    value = request.args.get(name, type=int)
    return value if value and value > 0 else None


def _query_string(params):
    """把非空参数拼成查询串，用于模板中保留筛选条件。"""
    return urlencode({k: v for k, v in params.items() if v not in (None, "")})


@web_bp.get("/")
def index():
    """美食列表页：支持分类、标签、关键词、价格与排序筛选。"""
    page = _positive_int("page") or 1
    filters = {
        "category": _positive_int("category"),
        "tag": request.args.get("tag") or None,
        "keyword": request.args.get("keyword") or None,
        "price_min": request.args.get("price_min", type=float),
        "price_max": request.args.get("price_max", type=float),
        "sort": request.args.get("sort") or None,
    }

    service = _build_service()
    result = service.list_foods(
        page=page,
        size=PAGE_SIZE,
        category_id=filters["category"],
        tag=filters["tag"],
        keyword=filters["keyword"],
        price_min=filters["price_min"],
        price_max=filters["price_max"],
        sort=filters["sort"],
    )
    total_pages = max(1, (result["total"] + PAGE_SIZE - 1) // PAGE_SIZE)

    # 标签链接保留除 tag 外的筛选条件；翻页链接保留全部条件
    without_tag = {k: v for k, v in filters.items() if k != "tag"}
    return render_template(
        "index.html",
        result=result,
        page=page,
        total_pages=total_pages,
        categories=service.list_categories(),
        tags=service.list_tags(),
        filters=filters,
        preserved_without_tag=_query_string(without_tag),
        preserved_all=_query_string(filters),
    )


@web_bp.get("/foods/<int:food_id>")
def food_detail(food_id):
    """美食详情页。"""
    detail = _build_service().get_detail(food_id)
    if detail is None:
        abort(404)
    return render_template("food_detail.html", food=detail)


@web_bp.app_errorhandler(404)
def not_found(error):
    """页面 404。"""
    return render_template("404.html"), 404
