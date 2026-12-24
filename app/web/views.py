# -*- coding: utf-8 -*-
"""表现层：服务端渲染的页面路由。

页面直接调用业务层获取数据，与接口层共用同一套 Service。
"""
import csv
import io
import re
from datetime import date
from urllib.parse import urlencode

from markupsafe import Markup, escape

from flask import (
    Blueprint,
    Response,
    abort,
    make_response,
    redirect,
    render_template,
    request,
    url_for,
)

from app import extensions
from app.config import Config
from app.repositories.comment_repository import CommentRepository
from app.repositories.favorite_repository import FavoriteRepository
from app.repositories.food_repository import FoodRepository
from app.repositories.history_repository import HistoryRepository
from app.repositories.preference_repository import PreferenceRepository
from app.repositories.rating_repository import RatingRepository
from app.repositories.user_repository import UserRepository
from app.services.admin_service import AdminError, AdminService
from app.services.comment_service import CommentError, CommentService
from app.services.favorite_service import FavoriteError, FavoriteService
from app.services.food_service import FoodService
from app.services.history_service import HistoryError, HistoryService
from app.services.personalized_service import PersonalizedService
from app.services.preference_service import PreferenceError, PreferenceService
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


def _build_comment_service():
    """按请求创建评分评论服务。"""
    session = extensions.db_session()
    return CommentService(
        FoodRepository(session),
        RatingRepository(session),
        CommentRepository(session),
        UserRepository(session),
    )


def _build_favorite_service():
    """按请求创建收藏服务。"""
    session = extensions.db_session()
    return FavoriteService(
        FoodRepository(session),
        RatingRepository(session),
        FavoriteRepository(session),
    )


def _build_history_service():
    """按请求创建浏览历史服务。"""
    session = extensions.db_session()
    return HistoryService(
        FoodRepository(session), RatingRepository(session), HistoryRepository(session)
    )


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
    """按请求创建偏好服务。"""
    session = extensions.db_session()
    return PreferenceService(PreferenceRepository(session), FoodRepository(session))


def _build_admin_service():
    """按请求创建管理端服务。"""
    session = extensions.db_session()
    return AdminService(
        FoodRepository(session),
        UserRepository(session),
        CommentRepository(session),
        RatingRepository(session),
    )


def _positive_int(name):
    """读取正整数查询参数，非法或缺失返回 None。"""
    value = request.args.get(name, type=int)
    return value if value and value > 0 else None


def _query_string(params):
    """把非空参数拼成查询串，用于模板中保留筛选条件。"""
    return urlencode({k: v for k, v in params.items() if v not in (None, "")})


@web_bp.app_template_filter("highlight")
def highlight(text, keyword):
    """把文本中命中的关键词包上 <mark>，先转义再替换避免注入。"""
    if not keyword:
        return text
    escaped_text = str(escape(text))
    pattern = re.escape(str(escape(keyword)))
    return Markup(
        re.sub(f"({pattern})", r"<mark>\1</mark>", escaped_text, flags=re.IGNORECASE)
    )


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

    # 登录用户在首页展示个性化推荐
    personalized = []
    payload = decode_token(request.cookies.get(COOKIE_NAME))
    if payload:
        personalized = _build_personalized_service().recommend(payload["user_id"])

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
        personalized=personalized,
        preserved_without_tag=_query_string(without_tag),
        preserved_all=_query_string(filters),
    )


@web_bp.get("/foods/<int:food_id>")
def food_detail(food_id):
    """美食详情页：含评分统计与评论列表。"""
    detail = _build_food_service().get_detail(food_id)
    if detail is None:
        abort(404)

    payload = decode_token(request.cookies.get(COOKIE_NAME))
    if payload:
        # 登录用户访问详情页即记录一次浏览历史（失败不影响页面展示）
        try:
            _build_history_service().record(payload["user_id"], food_id)
        except HistoryError:
            pass

    service = _build_comment_service()
    my_rating = (
        service.get_my_rating(payload["user_id"], food_id) if payload else None
    )
    is_favorite = (
        _build_favorite_service().is_favorite(payload["user_id"], food_id)
        if payload
        else False
    )

    related = _build_food_service().list_related(food_id)
    same_shop = _build_food_service().list_same_merchant(food_id)

    # 详情页评论每页 5 条
    comment_page = _positive_int("comment_page") or 1
    comment_result = service.list_comments(food_id, page=comment_page, size=5)
    comment_total_pages = max(1, (comment_result["total"] + 4) // 5)
    return render_template(
        "food_detail.html",
        food=detail,
        comments=comment_result["list"],
        comment_total=comment_result["total"],
        comment_page=comment_page,
        comment_total_pages=comment_total_pages,
        related=related,
        same_shop=same_shop,
        my_rating=my_rating,
        is_favorite=is_favorite,
        message=request.args.get("message"),
        error=request.args.get("error"),
    )


@web_bp.post("/foods/<int:food_id>/rating")
def rate_food(food_id):
    """页面表单提交评分，成功后回到详情页。"""
    payload = decode_token(request.cookies.get(COOKIE_NAME))
    if payload is None:
        return redirect(
            url_for("web.login_page", next=url_for("web.food_detail", food_id=food_id))
        )
    try:
        _build_comment_service().submit_rating(
            payload["user_id"], food_id, request.form.get("score")
        )
    except CommentError as error:
        return redirect(url_for("web.food_detail", food_id=food_id, error=error.message))
    return redirect(url_for("web.food_detail", food_id=food_id, message="评分已提交"))


@web_bp.post("/foods/<int:food_id>/comments")
def add_comment(food_id):
    """页面表单发表评论。"""
    payload = decode_token(request.cookies.get(COOKIE_NAME))
    if payload is None:
        return redirect(
            url_for("web.login_page", next=url_for("web.food_detail", food_id=food_id))
        )
    try:
        _build_comment_service().add_comment(
            payload["user_id"], food_id, request.form.get("content")
        )
    except CommentError as error:
        return redirect(url_for("web.food_detail", food_id=food_id, error=error.message))
    return redirect(url_for("web.food_detail", food_id=food_id, message="评论已发表"))


@web_bp.post("/foods/<int:food_id>/comments/<int:comment_id>/delete")
def delete_comment(food_id, comment_id):
    """删除自己的评论（管理员可删任意评论）。"""
    payload = decode_token(request.cookies.get(COOKIE_NAME))
    if payload is None:
        return redirect(
            url_for("web.login_page", next=url_for("web.food_detail", food_id=food_id))
        )
    try:
        _build_comment_service().delete_comment(
            payload["user_id"], payload.get("role", 0), comment_id
        )
    except CommentError as error:
        return redirect(url_for("web.food_detail", food_id=food_id, error=error.message))
    return redirect(url_for("web.food_detail", food_id=food_id, message="评论已删除"))


@web_bp.post("/foods/<int:food_id>/favorite/toggle")
def toggle_favorite(food_id):
    """收藏 / 取消收藏，切换后回到详情页。"""
    payload = decode_token(request.cookies.get(COOKIE_NAME))
    if payload is None:
        return redirect(
            url_for("web.login_page", next=url_for("web.food_detail", food_id=food_id))
        )

    service = _build_favorite_service()
    try:
        if service.is_favorite(payload["user_id"], food_id):
            service.remove(payload["user_id"], food_id)
            message = "已取消收藏"
        else:
            service.add(payload["user_id"], food_id)
            message = "已加入收藏"
    except FavoriteError as error:
        return redirect(url_for("web.food_detail", food_id=food_id, error=error.message))
    return redirect(url_for("web.food_detail", food_id=food_id, message=message))


@web_bp.get("/favorites")
def favorites():
    """我的收藏页，需要登录。"""
    payload = decode_token(request.cookies.get(COOKIE_NAME))
    if payload is None:
        return redirect(url_for("web.login_page", next=url_for("web.favorites")))
    foods = _build_favorite_service().list_favorites(payload["user_id"])
    return render_template("favorites.html", foods=foods)


def _require_admin():
    """管理页守卫：未登录跳登录页，非管理员返回 403。

    返回 (payload, response)；payload 非空表示校验通过。
    """
    payload = decode_token(request.cookies.get(COOKIE_NAME))
    if payload is None:
        return None, redirect(
            url_for("web.login_page", next=request.path)
        )
    if payload.get("role") != 1:
        abort(403)
    return payload, None


@web_bp.get("/admin")
def admin_home():
    """管理后台首页：统计、美食上下架、评论治理。"""
    _, response = _require_admin()
    if response:
        return response

    service = _build_admin_service()
    food_q = (request.args.get("q") or "").strip()
    food_status = request.args.get("status") or ""
    comment_q = (request.args.get("cq") or "").strip()
    comment_status = request.args.get("cstatus") or ""
    user_q = (request.args.get("uq") or "").strip()
    user_role = request.args.get("urole") or ""
    return render_template(
        "admin.html",
        overview=service.overview(),
        charts=service.charts(),
        foods=service.list_foods(keyword=food_q or None, status=food_status or None),
        food_q=food_q,
        food_status=food_status,
        comment_q=comment_q,
        comment_status=comment_status,
        users=service.list_users(keyword=user_q or None, role=user_role or None),
        user_q=user_q,
        user_role=user_role,
        comments=service.list_comments(
            keyword=comment_q or None, status=comment_status or None
        ),
        message=request.args.get("message"),
        error=request.args.get("error"),
    )


def _food_form_data():
    """从表单读取美食字段，交给服务层校验。"""
    return {
        "name": request.form.get("name"),
        "category_id": request.form.get("category_id"),
        "price_min": request.form.get("price_min"),
        "price_max": request.form.get("price_max"),
        "distance": request.form.get("distance"),
        "taste": request.form.get("taste"),
        "business_hours": request.form.get("business_hours"),
        "location": request.form.get("location"),
        "description": request.form.get("description"),
        "tag_ids": request.form.getlist("tag_ids"),
    }


def _form_food(data, food_id=None):
    """校验失败时把用户输入回填到表单。"""
    food = {key: value for key, value in data.items() if key != "tag_ids"}
    food["tag_ids"] = [int(t) for t in data["tag_ids"] if str(t).isdigit()]
    if food_id is not None:
        food["food_id"] = food_id
    return food


@web_bp.get("/admin/foods/new")
def admin_food_new():
    """新增美食表单。"""
    _, response = _require_admin()
    if response:
        return response
    service = _build_admin_service()
    return render_template(
        "food_form.html",
        food=None,
        categories=service.list_categories(),
        tags=service.list_tags(),
        error=None,
    )


@web_bp.post("/admin/foods/new")
def admin_food_create():
    """提交新增美食。"""
    _, response = _require_admin()
    if response:
        return response

    service = _build_admin_service()
    data = _food_form_data()
    try:
        service.create_food(data)
    except AdminError as error:
        return (
            render_template(
                "food_form.html",
                food=_form_food(data),
                categories=service.list_categories(),
                tags=service.list_tags(),
                error=error.message,
            ),
            400,
        )
    return redirect(url_for("web.admin_home", message="美食已添加"))


@web_bp.get("/admin/foods/<int:food_id>/edit")
def admin_food_edit(food_id):
    """编辑美食表单。"""
    _, response = _require_admin()
    if response:
        return response

    service = _build_admin_service()
    try:
        food = service.get_food_form(food_id)
    except AdminError as error:
        return redirect(url_for("web.admin_home", error=error.message))
    return render_template(
        "food_form.html",
        food=food,
        categories=service.list_categories(),
        tags=service.list_tags(),
        error=None,
    )


@web_bp.post("/admin/foods/<int:food_id>/edit")
def admin_food_update(food_id):
    """提交修改后的美食信息。"""
    _, response = _require_admin()
    if response:
        return response

    service = _build_admin_service()
    data = _food_form_data()
    try:
        service.update_food(food_id, data)
    except AdminError as error:
        return (
            render_template(
                "food_form.html",
                food=_form_food(data, food_id=food_id),
                categories=service.list_categories(),
                tags=service.list_tags(),
                error=error.message,
            ),
            400,
        )
    return redirect(url_for("web.admin_home", message="美食信息已更新"))


def _csv_response(rows, filename):
    """把二维数据转成带 BOM 的 CSV 下载响应（Excel 可直接打开）。"""
    buffer = io.StringIO()
    csv.writer(buffer).writerows(rows)
    data = buffer.getvalue().encode("utf-8-sig")
    return Response(
        data,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@web_bp.get("/admin/export/foods.csv")
def admin_export_foods():
    """导出美食 CSV。"""
    _, response = _require_admin()
    if response:
        return response
    rows = _build_admin_service().export_foods()
    return _csv_response(rows, f"foods_{date.today():%Y%m%d}.csv")


@web_bp.get("/admin/export/comments.csv")
def admin_export_comments():
    """导出评论 CSV。"""
    _, response = _require_admin()
    if response:
        return response
    rows = _build_admin_service().export_comments()
    return _csv_response(rows, f"comments_{date.today():%Y%m%d}.csv")


@web_bp.post("/admin/users/<int:user_id>/toggle")
def admin_toggle_user(user_id):
    """禁用 / 启用用户账号。"""
    _, response = _require_admin()
    if response:
        return response

    try:
        _build_admin_service().toggle_user_status(user_id)
    except AdminError as error:
        return redirect(url_for("web.admin_home", error=error.message))
    return redirect(url_for("web.admin_home", message="用户状态已更新"))


@web_bp.post("/admin/foods/<int:food_id>/toggle")
def admin_toggle_food(food_id):
    """上架 / 下架切换。"""
    _, response = _require_admin()
    if response:
        return response

    try:
        _build_admin_service().toggle_food(food_id)
    except AdminError as error:
        return redirect(url_for("web.admin_home", error=error.message))
    return redirect(url_for("web.admin_home", message="已切换上架状态"))


@web_bp.post("/admin/comments/<int:comment_id>/status")
def admin_comment_status(comment_id):
    """隐藏 / 恢复评论。"""
    _, response = _require_admin()
    if response:
        return response

    try:
        _build_admin_service().set_comment_status(
            comment_id, request.form.get("status")
        )
    except AdminError as error:
        return redirect(url_for("web.admin_home", error=error.message))
    return redirect(url_for("web.admin_home", message="评论状态已更新"))


@web_bp.post("/admin/comments/<int:comment_id>/delete")
def admin_delete_comment(comment_id):
    """管理员删除评论。"""
    _, response = _require_admin()
    if response:
        return response

    try:
        _build_admin_service().delete_comment(comment_id)
    except AdminError as error:
        return redirect(url_for("web.admin_home", error=error.message))
    return redirect(url_for("web.admin_home", message="评论已删除"))


@web_bp.get("/history")
def history():
    """浏览历史页，需要登录。"""
    payload = decode_token(request.cookies.get(COOKIE_NAME))
    if payload is None:
        return redirect(url_for("web.login_page", next=url_for("web.history")))
    items = _build_history_service().list_history(payload["user_id"])
    return render_template("history.html", items=items)


@web_bp.post("/history/clear")
def clear_history():
    """清空浏览历史。"""
    payload = decode_token(request.cookies.get(COOKIE_NAME))
    if payload is None:
        return redirect(url_for("web.login_page", next=url_for("web.history")))
    _build_history_service().clear(payload["user_id"])
    return redirect(url_for("web.history"))


def _render_settings(
    payload,
    message=None,
    error=None,
    pwd_message=None,
    pwd_error=None,
    profile_message=None,
    profile_error=None,
):
    """渲染设置页（饮食偏好、修改密码、个人资料共用）。"""
    return render_template(
        "settings.html",
        prefs=_build_preference_service().get(payload["user_id"]),
        tags=_build_food_service().list_tags(),
        message=message,
        error=error,
        pwd_message=pwd_message,
        pwd_error=pwd_error,
        profile_message=profile_message,
        profile_error=profile_error,
    )


@web_bp.get("/my-comments")
def my_comments():
    """我的评论页，需要登录。"""
    payload = decode_token(request.cookies.get(COOKIE_NAME))
    if payload is None:
        return redirect(url_for("web.login_page", next=url_for("web.my_comments")))
    items = _build_comment_service().list_my_comments(payload["user_id"])
    return render_template(
        "my_comments.html", items=items, message=request.args.get("message")
    )


@web_bp.post("/my-comments/<int:comment_id>/delete")
def my_comment_delete(comment_id):
    """在我的评论页删除自己的评论。"""
    payload = decode_token(request.cookies.get(COOKIE_NAME))
    if payload is None:
        return redirect(url_for("web.login_page", next=url_for("web.my_comments")))
    try:
        _build_comment_service().delete_comment(
            payload["user_id"], payload.get("role", 0), comment_id
        )
    except CommentError as error:
        return redirect(url_for("web.my_comments", message=error.message))
    return redirect(url_for("web.my_comments", message="评论已删除"))


@web_bp.get("/settings")
def settings():
    """设置页（饮食偏好 + 修改密码 + 个人资料），需要登录。"""
    payload = decode_token(request.cookies.get(COOKIE_NAME))
    if payload is None:
        return redirect(url_for("web.login_page", next=url_for("web.settings")))
    return _render_settings(
        payload,
        message=request.args.get("message"),
        pwd_message=request.args.get("pwd_message"),
        profile_message=request.args.get("profile_message"),
    )


@web_bp.post("/settings/email")
def settings_email():
    """修改邮箱表单。"""
    payload = decode_token(request.cookies.get(COOKIE_NAME))
    if payload is None:
        return redirect(url_for("web.login_page", next=url_for("web.settings")))

    try:
        _build_user_service().update_email(
            payload["user_id"], request.form.get("email", "")
        )
    except UserError as error:
        return _render_settings(payload, profile_error=error.message), 400
    return redirect(url_for("web.settings", profile_message="邮箱已更新"))


@web_bp.post("/settings/password")
def settings_password():
    """修改密码表单。"""
    payload = decode_token(request.cookies.get(COOKIE_NAME))
    if payload is None:
        return redirect(url_for("web.login_page", next=url_for("web.settings")))

    old_password = request.form.get("old_password", "")
    new_password = request.form.get("new_password", "")
    confirm = request.form.get("confirm", "")
    if new_password != confirm:
        return _render_settings(payload, pwd_error="两次输入的新密码不一致"), 400

    try:
        _build_user_service().change_password(
            payload["user_id"], old_password, new_password
        )
    except UserError as error:
        return _render_settings(payload, pwd_error=error.message), 400
    return redirect(url_for("web.settings", pwd_message="密码已修改"))


@web_bp.post("/settings")
def settings_save():
    """保存饮食偏好。"""
    payload = decode_token(request.cookies.get(COOKIE_NAME))
    if payload is None:
        return redirect(url_for("web.login_page", next=url_for("web.settings")))

    vegan = request.form.get("vegan") == "on"
    avoid_tags = request.form.getlist("avoid_tags")
    like_tags = request.form.getlist("like_tags")
    try:
        _build_preference_service().update(
            payload["user_id"], vegan, avoid_tags, like_tags
        )
    except PreferenceError as error:
        return (
            render_template(
                "settings.html",
                prefs={
                    "vegan": vegan,
                    "avoid_tags": avoid_tags,
                    "like_tags": like_tags,
                },
                tags=_build_food_service().list_tags(),
                message=None,
                error=error.message,
            ),
            400,
        )
    return redirect(url_for("web.settings", message="偏好已保存"))


@web_bp.get("/login")
def login_page():
    """登录页面。"""
    return render_template(
        "login.html", error=None, username="", next=request.args.get("next", "")
    )


@web_bp.post("/login")
def login_submit():
    """处理登录表单，成功后写入鉴权 Cookie。"""
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    next_url = request.form.get("next", "")
    try:
        data = _build_user_service().login(username, password)
    except UserError as error:
        return (
            render_template(
                "login.html",
                error=error.message,
                username=username,
                next=next_url,
            ),
            400,
        )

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


@web_bp.app_errorhandler(403)
def forbidden(error):
    """页面 403：非管理员访问管理后台。"""
    return render_template("403.html"), 403
