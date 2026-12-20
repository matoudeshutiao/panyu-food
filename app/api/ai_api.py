# -*- coding: utf-8 -*-
"""AI 美食助手接口。"""
from flask import Blueprint, current_app, jsonify, request

from app import extensions
from app.repositories.food_repository import FoodRepository
from app.repositories.preference_repository import PreferenceRepository
from app.repositories.rating_repository import RatingRepository
from app.services.ai_service import AiError, AiService
from app.services.token_service import decode_token

ai_bp = Blueprint("ai", __name__, url_prefix="/api")


def _build_service():
    """按请求创建 AI 助手服务。"""
    session = extensions.db_session()
    config = current_app.config
    return AiService(
        FoodRepository(session),
        RatingRepository(session),
        PreferenceRepository(session),
        api_base=config.get("AI_API_BASE", ""),
        api_key=config.get("AI_API_KEY", ""),
        model=config.get("AI_MODEL", ""),
        timeout=config.get("AI_TIMEOUT", 30),
    )


def _current_user_id():
    """从请求头或登录 Cookie 中取用户 ID（未登录返回 None）。"""
    header = request.headers.get("Authorization", "")
    token = header[7:].strip() if header.startswith("Bearer ") else None
    if not token:
        token = request.cookies.get("token")
    payload = decode_token(token)
    return payload["user_id"] if payload else None


@ai_bp.post("/ai/chat")
def ai_chat():
    """AI 美食助手对话：{message, history?}。"""
    payload = request.get_json(silent=True) or {}
    try:
        data = _build_service().chat(
            payload.get("message"), payload.get("history"), _current_user_id()
        )
    except AiError as error:
        return jsonify({"code": error.code, "message": error.message, "data": None}), 400
    return jsonify({"code": 0, "message": "ok", "data": data})
