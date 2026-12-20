# -*- coding: utf-8 -*-
"""用户模块业务逻辑：注册、登录、个人信息。"""
import re

from werkzeug.security import check_password_hash, generate_password_hash

from app.models import User
from app.services.token_service import create_token

MIN_USERNAME_LENGTH = 3
MIN_PASSWORD_LENGTH = 6
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserError(Exception):
    """业务异常，携带对外错误码。"""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class UserService:
    """用户服务。"""

    def __init__(self, user_repo):
        self.user_repo = user_repo

    def register(self, username, password, email=None):
        """注册新用户，成功返回用户信息（不含密码）。"""
        username = (username or "").strip()
        password = password or ""
        email = (email or "").strip() or None

        if len(username) < MIN_USERNAME_LENGTH:
            raise UserError(1001, f"用户名至少 {MIN_USERNAME_LENGTH} 个字符")
        if len(password) < MIN_PASSWORD_LENGTH:
            raise UserError(1001, f"密码至少 {MIN_PASSWORD_LENGTH} 个字符")
        if self.user_repo.find_by_username(username):
            raise UserError(1002, "用户名已存在")
        if email and self.user_repo.find_by_email(email):
            raise UserError(1002, "邮箱已被注册")

        user = User(
            username=username,
            password=generate_password_hash(password),
            email=email,
            role=0,
        )
        self.user_repo.save(user)
        return self._to_dict(user)

    def login(self, username, password):
        """校验账号密码，成功返回令牌与用户信息。"""
        user = self.user_repo.find_by_username((username or "").strip())
        if user is None or not check_password_hash(user.password, password or ""):
            raise UserError(1003, "用户名或密码错误")
        if getattr(user, "status", 1) != 1:
            raise UserError(1006, "账号已被禁用，请联系管理员")

        token = create_token(user.user_id, user.username, user.role)
        return {"token": token, "user": self._to_dict(user)}

    def change_password(self, user_id, old_password, new_password):
        """修改密码：校验原密码与新密码长度。"""
        user = self.user_repo.find_by_id(user_id)
        if user is None:
            raise UserError(1004, "用户不存在")
        if not check_password_hash(user.password, old_password or ""):
            raise UserError(1003, "原密码错误")

        new_password = new_password or ""
        if len(new_password) < MIN_PASSWORD_LENGTH:
            raise UserError(1001, f"新密码至少 {MIN_PASSWORD_LENGTH} 个字符")

        user.password = generate_password_hash(new_password)
        self.user_repo.save(user)

    def update_email(self, user_id, email):
        """修改邮箱：校验格式并保证唯一。"""
        user = self.user_repo.find_by_id(user_id)
        if user is None:
            raise UserError(1004, "用户不存在")

        email = (email or "").strip()
        if not email:
            raise UserError(1001, "邮箱不能为空")
        if not EMAIL_PATTERN.match(email):
            raise UserError(1001, "邮箱格式不正确")

        existing = self.user_repo.find_by_email(email)
        if existing is not None and existing.user_id != user_id:
            raise UserError(1002, "邮箱已被注册")

        user.email = email
        self.user_repo.save(user)
        return self._to_dict(user)

    def get_profile(self, user_id):
        """查询用户信息。"""
        user = self.user_repo.find_by_id(user_id)
        if user is None:
            raise UserError(1004, "用户不存在")
        return self._to_dict(user)

    @staticmethod
    def _to_dict(user):
        """转换为对外字典，绝不包含密码。"""
        return {
            "user_id": user.user_id,
            "username": user.username,
            "email": user.email,
            "role": user.role,
            "created_at": user.created_at.strftime("%Y-%m-%d %H:%M:%S")
            if user.created_at
            else None,
        }
