# -*- coding: utf-8 -*-
"""美食数据访问层：负责构造查询条件并访问数据库。"""
from sqlalchemy import func

from app.models import Category, Food, Rating, Tag
from app.repositories.base_repository import BaseRepository


class FoodRepository(BaseRepository):
    """美食与分类、标签的数据访问。"""

    def find_by_id(self, food_id):
        """按 ID 查询美食（含分类与标签）。"""
        return self.session.get(Food, food_id)

    def find_by_conditions(
        self,
        page=1,
        size=10,
        category_id=None,
        tag=None,
        keyword=None,
        price_min=None,
        price_max=None,
        sort=None,
    ):
        """按条件分页查询美食，返回 (列表, 总数)。

        价格区间按“区间有交集”匹配：美食最高价 >= 用户最低价，
        且美食最低价 <= 用户最高价。
        """
        query = self.session.query(Food).filter(Food.status == 1)

        if category_id:
            query = query.filter(Food.category_id == category_id)
        if keyword:
            query = query.filter(Food.name.like(f"%{keyword}%"))
        if price_min is not None:
            query = query.filter(Food.price_max >= price_min)
        if price_max is not None:
            query = query.filter(Food.price_min <= price_max)
        if tag:
            query = query.join(Food.tags).filter(Tag.name == tag)

        total = query.count()

        if sort == "price_asc":
            query = query.order_by(Food.price_min.asc())
        elif sort == "distance_asc":
            query = query.order_by(Food.distance.asc())
        elif sort == "rating_desc":
            avg_score = (
                self.session.query(func.avg(Rating.score))
                .filter(Rating.food_id == Food.food_id)
                .correlate(Food)
                .scalar_subquery()
            )
            query = query.order_by(
                func.coalesce(avg_score, 0).desc(), Food.food_id.asc()
            )
        else:
            query = query.order_by(Food.food_id.asc())

        items = query.offset((page - 1) * size).limit(size).all()
        return items, total

    def find_all_admin(self):
        """管理端：包含下架菜品在内的全部美食。"""
        return self.session.query(Food).order_by(Food.food_id.asc()).all()

    def find_all_categories(self):
        """查询全部分类。"""
        return self.session.query(Category).order_by(Category.category_id).all()

    def find_all_tags(self):
        """查询全部健康标签。"""
        return self.session.query(Tag).order_by(Tag.tag_id).all()
