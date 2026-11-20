# -*- coding: utf-8 -*-
"""JWT 登录令牌的生成与校验。"""
from datetime import datetime, timedelta, timezone

import jwt

from app.config import Config

ALGORITHM = "HS256"


def create_token(user_id, username, role):
    """为用户生成 JWT，有效期由配置决定。"""
    now = datetime.now(timezone.utc)
    payload = {
        "user_id": user_id,
        "username": username,
        "role": role,
        "iat": now,
        "exp": now + timedelta(hours=Config.JWT_EXPIRES_HOURS),
    }
    return jwt.encode(payload, Config.SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token):
    """解析 JWT，非法或过期时返回 None。"""
    if not token:
        return None
    try:
        return jwt.decode(token, Config.SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
