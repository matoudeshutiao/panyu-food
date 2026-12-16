# -*- coding: utf-8 -*-
"""评分评论模块业务逻辑：提交评分、发表与删除评论、评论列表。"""
from app.models import Comment, Rating

MIN_SCORE = 1
MAX_SCORE = 5
MIN_CONTENT_LENGTH = 1
MAX_CONTENT_LENGTH = 500
DEFAULT_COMMENT_PAGE_SIZE = 10
MAX_COMMENT_PAGE_SIZE = 50

# 演示用敏感词表：命中任意一个即拒绝发表
SENSITIVE_WORDS = ("广告", "代购", "加微信", "色情", "赌博")


class CommentError(Exception):
    """评分评论业务异常，携带对外错误码。"""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class CommentService:
    """评分与评论服务。"""

    def __init__(self, food_repo, rating_repo, comment_repo, user_repo):
        # 四个仓库分别来自美食、评分、评论、用户模块
        self.food_repo = food_repo
        self.rating_repo = rating_repo
        self.comment_repo = comment_repo
        self.user_repo = user_repo

    def submit_rating(self, user_id, food_id, score):
        """提交评分；同一用户重复提交视为修改。"""
        try:
            score = int(score)
        except (TypeError, ValueError):
            raise CommentError(2001, f"评分必须是 {MIN_SCORE}-{MAX_SCORE} 的整数")
        if score < MIN_SCORE or score > MAX_SCORE:
            raise CommentError(2001, f"评分必须在 {MIN_SCORE}-{MAX_SCORE} 之间")

        self._ensure_food_on_shelf(food_id)

        rating = self.rating_repo.find_by_user_and_food(user_id, food_id)
        if rating is None:
            self.rating_repo.save(
                Rating(user_id=user_id, food_id=food_id, score=score)
            )
        else:
            rating.score = score
            self.rating_repo.save(rating)

        return {
            "food_id": food_id,
            "score": score,
            "avg_rating": self.rating_repo.avg_score(food_id),
        }

    def get_my_rating(self, user_id, food_id):
        """当前用户对该菜品的评分，没评过返回 None。"""
        rating = self.rating_repo.find_by_user_and_food(user_id, food_id)
        return rating.score if rating else None

    def add_comment(self, user_id, food_id, content):
        """发表评论，内容长度 1-500 字符，且不能包含敏感词。"""
        content = (content or "").strip()
        if len(content) < MIN_CONTENT_LENGTH:
            raise CommentError(2001, "评论内容不能为空")
        if len(content) > MAX_CONTENT_LENGTH:
            raise CommentError(2001, f"评论不能超过 {MAX_CONTENT_LENGTH} 个字符")
        if self._contains_sensitive(content):
            raise CommentError(2005, "评论包含敏感词，请修改后再提交")

        self._ensure_food_on_shelf(food_id)

        comment = Comment(user_id=user_id, food_id=food_id, content=content, status=1)
        self.comment_repo.save(comment)
        return self._to_dict(comment, self._username(user_id))

    def list_comments(self, food_id, page=1, size=DEFAULT_COMMENT_PAGE_SIZE):
        """菜品下正常状态的评论分页，最新的在前。"""
        page = max(1, int(page))
        size = min(max(1, int(size)), MAX_COMMENT_PAGE_SIZE)
        rows = self.comment_repo.list_by_food(
            food_id, offset=(page - 1) * size, limit=size
        )
        return {
            "page": page,
            "size": size,
            "total": self.comment_repo.count_by_food(food_id),
            "list": [self._to_dict(comment, username) for comment, username in rows],
        }

    def list_my_comments(self, user_id):
        """当前用户发表过的评论（含被隐藏的），最新的在前。"""
        rows = self.comment_repo.list_by_user(user_id)
        return [
            {
                "comment_id": comment.comment_id,
                "food_id": comment.food_id,
                "food_name": food_name,
                "content": comment.content,
                "status": comment.status,
                "created_at": comment.created_at.strftime("%Y-%m-%d %H:%M")
                if comment.created_at
                else None,
            }
            for comment, food_name in rows
        ]

    def delete_comment(self, user_id, role, comment_id):
        """删除评论：本人或管理员可删。"""
        comment = self.comment_repo.find_by_id(comment_id)
        if comment is None:
            raise CommentError(2003, "评论不存在")
        if comment.user_id != user_id and role != 1:
            raise CommentError(2004, "只能删除自己的评论")
        self.comment_repo.delete(comment)

    def _ensure_food_on_shelf(self, food_id):
        """校验菜品存在且已上架。"""
        food = self.food_repo.find_by_id(food_id)
        if food is None or food.status != 1:
            raise CommentError(2002, "美食不存在或已下架")
        return food

    @staticmethod
    def _contains_sensitive(content):
        """是否包含敏感词（简单子串匹配）。"""
        return any(word in content for word in SENSITIVE_WORDS)

    def _username(self, user_id):
        user = self.user_repo.find_by_id(user_id)
        return user.username if user else "匿名用户"

    @staticmethod
    def _to_dict(comment, username):
        """转换为对外字典。"""
        return {
            "comment_id": comment.comment_id,
            "user_id": comment.user_id,
            "username": username,
            "food_id": comment.food_id,
            "content": comment.content,
            "status": comment.status,
            "created_at": comment.created_at.strftime("%Y-%m-%d %H:%M")
            if comment.created_at
            else None,
        }
