# -*- coding: utf-8 -*-
"""表现层：服务端渲染的页面路由。

页面直接调用业务层获取数据，与接口层共用同一套 Service。
"""
from urllib.parse import urlencode

from flask import (
    Blueprint,
    abort,
    make_response,
    redirect,
    render_template,
    request,
    url_for,
)

from app import extensions
from app.config import Config
from app.repositories.food_repository import FoodRepository
from app.repositories.rating_repository import RatingRepository
from app.repositories.user_repository import UserRepository
from app.services.food_service import FoodService
from app.services.token_service import decode_token
from app.services.user_service import UserError, UserService

web_bp = Blueprint("web", __name__)

PAGE_SIZE = 12
COOKIE_NAME = "token"


def _build_food_service():
    """按请求创建美食服务。"""
    session = extensions.db_session()
    return FoodService(FoodRepository(session), RatingRepository(session))


def _build_user_service():
    """按请求创建用户服务。"""
    session = extensions.db_session()
    return UserService(UserRepository(session))


def _positive_int(name):
    """读取正整数查询参数，非法或缺失返回 None。"""
    value = request.args.get(name, type=int)
    return value if value and value > 0 else None


def _query_string(params):
    """把非空参数拼成查询串，用于模板中保留筛选条件。"""
    return urlencode({k: v for k, v in params.items() if v not in (None, "")})


@web_bp.app_context_processor
def inject_current_user():
    """把当前登录用户注入所有模板。"""
    payload = decode_token(request.cookies.get(COOKIE_NAME))
    user = None
    if payload:
        try:
            user = _build_user_service().get_profile(payload["user_id"])
        except UserError:
            user = None
    return {"current_user": user}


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

    service = _build_food_service()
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
    detail = _build_food_service().get_detail(food_id)
    if detail is None:
        abort(404)
    return render_template("food_detail.html", food=detail)


@web_bp.get("/login")
def login_page():
    """登录页面。"""
    return render_template("login.html", error=None, username="")


@web_bp.post("/login")
def login_submit():
    """处理登录表单，成功后写入鉴权 Cookie。"""
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    try:
        data = _build_user_service().login(username, password)
    except UserError as error:
        return render_template("login.html", error=error.message, username=username), 400

    target = request.form.get("next", "")
    if not target.startswith("/") or target.startswith("//"):
        target = url_for("web.index")

    response = make_response(redirect(target))
    response.set_cookie(
        COOKIE_NAME,
        data["token"],
        httponly=True,
        samesite="Lax",
        max_age=Config.JWT_EXPIRES_HOURS * 3600,
    )
    return response


@web_bp.get("/register")
def register_page():
    """注册页面。"""
    return render_template("register.html", error=None, username="", email="")


@web_bp.post("/register")
def register_submit():
    """处理注册表单。"""
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    confirm = request.form.get("confirm", "")
    email = request.form.get("email", "").strip()

    if password != confirm:
        return (
            render_template(
                "register.html",
                error="两次输入的密码不一致",
                username=username,
                email=email,
            ),
            400,
        )

    try:
        _build_user_service().register(username, password, email)
    except UserError as error:
        return (
            render_template(
                "register.html", error=error.message, username=username, email=email
            ),
            400,
        )
    return redirect(url_for("web.login_page"))


@web_bp.get("/logout")
def logout():
    """退出登录，清除令牌。"""
    response = make_response(redirect(url_for("web.index")))
    response.delete_cookie(COOKIE_NAME)
    return response


@web_bp.app_errorhandler(404)
def not_found(error):
    """页面 404。"""
    return render_template("404.html"), 404
