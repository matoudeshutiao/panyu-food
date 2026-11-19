# -*- coding: utf-8 -*-
"""美食模块实体：分类、健康标签、美食。"""
from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Table,
)
from sqlalchemy.orm import relationship

from app.models.base import Base

# 美食与健康标签是多对多关系，用关联表承载
food_tag = Table(
    "food_tag",
    Base.metadata,
    Column("food_id", Integer, ForeignKey("food.food_id"), primary_key=True),
    Column("tag_id", Integer, ForeignKey("tag.tag_id"), primary_key=True),
)


class Category(Base):
    """美食分类，如面食、米饭快餐、甜品。"""

    __tablename__ = "category"

    category_id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False, unique=True)

    foods = relationship("Food", back_populates="category")

    def __repr__(self):
        return f"<Category {self.category_id}: {self.name}>"


class Tag(Base):
    """健康标签，如清淡、低卡、可素。"""

    __tablename__ = "tag"

    tag_id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False, unique=True)
    type = Column(String(20), nullable=False)

    foods = relationship("Food", secondary=food_tag, back_populates="tags")

    def __repr__(self):
        return f"<Tag {self.tag_id}: {self.name}>"


class Food(Base):
    """美食实体，对应食堂档口或周边餐厅。"""

    __tablename__ = "food"

    food_id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    category_id = Column(
        Integer, ForeignKey("category.category_id"), nullable=False, index=True
    )
    price_min = Column(Numeric(8, 2), nullable=False)
    price_max = Column(Numeric(8, 2), nullable=False)
    taste = Column(String(50))
    business_hours = Column(String(100))
    location = Column(String(200))
    distance = Column(Numeric(5, 2))
    image_url = Column(String(255))
    description = Column(String(500))
    status = Column(Integer, nullable=False, default=1)  # 1 上架 / 0 下架
    created_at = Column(DateTime, default=datetime.now)

    category = relationship("Category", back_populates="foods")
    tags = relationship("Tag", secondary=food_tag, back_populates="foods")

    def __repr__(self):
        return f"<Food {self.food_id}: {self.name}>"
