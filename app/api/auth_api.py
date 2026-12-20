# -*- coding: utf-8 -*-
"""用户认证接口：注册、登录、个人信息。"""
from flask import Blueprint, jsonify, request

from app import extensions
from app.api.deps import login_required
from app.repositories.user_repository import UserRepository
from app.services.user_service import UserError, UserService

auth_bp = Blueprint("auth", __name__, url_prefix="/api")


def _build_service():
    """按请求创建用户服务。"""
    session = extensions.db_session()
    return UserService(UserRepository(session))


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


@auth_bp.put("/user/password")
@login_required
def change_password():
    """修改当前登录用户的密码。"""
    payload = request.get_json(silent=True) or {}
    try:
        _build_service().change_password(
            request.user_id,
            payload.get("old_password"),
            payload.get("new_password"),
        )
    except UserError as error:
        status = 404 if error.code == 1004 else 400
        return jsonify({"code": error.code, "message": error.message, "data": None}), status
    return jsonify({"code": 0, "message": "ok", "data": None})


@auth_bp.put("/user/email")
@login_required
def update_email():
    """修改当前登录用户的邮箱。"""
    payload = request.get_json(silent=True) or {}
    try:
        user = _build_service().update_email(request.user_id, payload.get("email"))
    except UserError as error:
        if error.code == 1004:
            status = 404
        elif error.code == 1002:
            status = 409
        else:
            status = 400
        return jsonify({"code": error.code, "message": error.message, "data": None}), status
    return jsonify({"code": 0, "message": "ok", "data": user})


@auth_bp.get("/user/profile")
@login_required
def profile():
    """查看当前登录用户信息。"""
    try:
        user = _build_service().get_profile(request.user_id)
    except UserError as error:
        return jsonify({"code": error.code, "message": error.message, "data": None}), 404
    return jsonify({"code": 0, "message": "ok", "data": user})
