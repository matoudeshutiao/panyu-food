# -*- coding: utf-8 -*-
"""用户认证接口：注册、登录、个人信息。"""
from functools import wraps

from flask import Blueprint, jsonify, request

from app import extensions
from app.repositories.user_repository import UserRepository
from app.services.token_service import decode_token
from app.services.user_service import UserError, UserService

auth_bp = Blueprint("auth", __name__, url_prefix="/api")


def _build_service():
    """按请求创建用户服务。"""
    session = extensions.db_session()
    return UserService(UserRepository(session))


def _extract_token():
    """从 Authorization: Bearer <token> 中取出令牌。"""
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        return header[7:].strip()
    return None


def login_required(view):
    """校验令牌，通过后把 user_id 挂到 request 上。"""

    @wraps(view)
    def wrapper(*args, **kwargs):
        payload = decode_token(_extract_token())
        if payload is None:
            return jsonify({"code": 1004, "message": "未登录或令牌无效", "data": None}), 401
        request.user_id = payload["user_id"]
        request.user_role = payload.get("role", 0)
        return view(*args, **kwargs)

    return wrapper


@auth_bp.post("/auth/register")
def register():
    """注册新用户。"""
    payload = request.get_json(silent=True) or {}
    try:
        user = _build_service().register(
            payload.get("username"), payload.get("password"), payload.get("email")
        )
    except UserError as error:
        status = 409 if error.code == 1002 else 400
        return jsonify({"code": error.code, "message": error.message, "data": None}), status
    return jsonify({"code": 0, "message": "ok", "data": user}), 201


@auth_bp.post("/auth/login")
def login():
    """登录并返回 JWT。"""
    payload = request.get_json(silent=True) or {}
    try:
        data = _build_service().login(payload.get("username"), payload.get("password"))
    except UserError as error:
        return jsonify({"code": error.code, "message": error.message, "data": None}), 401
    return jsonify({"code": 0, "message": "ok", "data": data})


@auth_bp.get("/user/profile")
@login_required
def profile():
    """查看当前登录用户信息。"""
    try:
        user = _build_service().get_profile(request.user_id)
    except UserError as error:
        return jsonify({"code": error.code, "message": error.message, "data": None}), 404
    return jsonify({"code": 0, "message": "ok", "data": user})
