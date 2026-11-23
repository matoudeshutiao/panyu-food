# -*- coding: utf-8 -*-
"""接口层公共依赖：令牌提取与登录校验。"""
from functools import wraps

from flask import jsonify, request

from app.services.token_service import decode_token


def extract_token():
    """从 Authorization: Bearer <token> 中取出令牌。"""
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        return header[7:].strip()
    return None


def login_required(view):
    """校验令牌，通过后把 user_id / user_role 挂到 request 上。"""

    @wraps(view)
    def wrapper(*args, **kwargs):
        payload = decode_token(extract_token())
        if payload is None:
            return jsonify({"code": 1004, "message": "未登录或令牌无效", "data": None}), 401
        request.user_id = payload["user_id"]
        request.user_role = payload.get("role", 0)
        return view(*args, **kwargs)

    return wrapper
