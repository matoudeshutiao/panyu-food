# -*- coding: utf-8 -*-
"""初始化 SQLite 数据库并写入演示数据。

数据来源（可用 Excel 直接编辑）：
    data/seed_foods.csv    菜品数据
    data/seed_tags.csv     健康标签
    data/seed_ratings.csv  演示评分
    data/seed_comments.csv 演示评论

用法（在项目根目录执行）：
    python scripts/init_db.py
"""
import csv
import os
import sys
from datetime import datetime

# 让脚本能够导入 app 包
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.orm import sessionmaker  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

from app.config import Config, DATA_DIR  # noqa: E402
from app.extensions import init_engine  # noqa: E402
from app.models import Base, Category, Comment, Food, Rating, Tag, User  # noqa: E402

SEED_FOODS = os.path.join(DATA_DIR, "seed_foods.csv")
SEED_TAGS = os.path.join(DATA_DIR, "seed_tags.csv")
SEED_RATINGS = os.path.join(DATA_DIR, "seed_ratings.csv")
SEED_COMMENTS = os.path.join(DATA_DIR, "seed_comments.csv")
SEED_USERS = os.path.join(DATA_DIR, "seed_users.csv")

FOOD_COLUMNS = ["名称", "分类", "最低价", "最高价", "口味", "营业时间", "位置", "距离", "标签", "描述"]
TAG_COLUMNS = ["名称", "类型"]
RATING_COLUMNS = ["美食名称", "用户序号", "分数"]
COMMENT_COLUMNS = ["美食名称", "用户序号", "内容"]
USER_COLUMNS = ["用户名", "密码", "邮箱", "角色"]


def _read_csv(path, required_columns):
    """读取 CSV（兼容 Excel 保存的 UTF-8 BOM），返回字典列表。"""
    if not os.path.exists(path):
        raise FileNotFoundError(f"找不到数据文件：{path}")
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        headers = [h.strip() for h in (reader.fieldnames or [])]
        missing = [col for col in required_columns if col not in headers]
        if missing:
            raise ValueError(f"{os.path.basename(path)} 缺少列：{missing}")
        rows = []
        for raw in reader:
            row = {key.strip(): (value or "").strip() for key, value in raw.items() if key}
            if any(row.values()):
                rows.append(row)
    return rows


def _parse_price(value, food_name, field):
    """价格字段转数字，非法值抛出清晰错误。"""
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f"菜品「{food_name}」的{field}不是数字：{value!r}")


def _parse_int(value, food_name, field):
    """整数字段（距离、评分）转换。"""
    try:
        return int(float(value))
    except (TypeError, ValueError):
        raise ValueError(f"菜品「{food_name}」的{field}不是整数：{value!r}")


def init_database():
    """建表并写入演示数据。"""
    tag_rows = _read_csv(SEED_TAGS, TAG_COLUMNS)
    food_rows = _read_csv(SEED_FOODS, FOOD_COLUMNS)
    rating_rows = _read_csv(SEED_RATINGS, RATING_COLUMNS)
    comment_rows = _read_csv(SEED_COMMENTS, COMMENT_COLUMNS)
    user_rows = _read_csv(SEED_USERS, USER_COLUMNS)

    if not food_rows:
        raise ValueError("seed_foods.csv 是空的，至少需要一条菜品")

    # 分类按出现顺序去重
    category_names = []
    for row in food_rows:
        name = row["分类"]
        if not name:
            raise ValueError(f"菜品「{row['名称']}」缺少分类")
        if name not in category_names:
            category_names.append(name)

    tag_types = {}
    for row in tag_rows:
        name, tag_type = row["名称"], row["类型"]
        if not name or not tag_type:
            raise ValueError("seed_tags.csv 中「名称」和「类型」不能为空")
        tag_types[name] = tag_type

    engine = init_engine(Config.SQLALCHEMY_DATABASE_URI)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        for row in user_rows:
            username = row["用户名"]
            password = row["密码"]
            if not username or not password:
                raise ValueError("seed_users.csv 中用户名和密码不能为空")
            role = _parse_int(row["角色"], username, "角色") if row["角色"] else 0
            session.add(
                User(
                    username=username,
                    password=generate_password_hash(password),
                    email=row["邮箱"] or None,
                    role=role,
                    created_at=datetime.now(),
                )
            )
        session.flush()

        category_map = {}
        for name in category_names:
            category = Category(name=name)
            session.add(category)
            category_map[name] = category

        tag_map = {}
        for name, tag_type in tag_types.items():
            tag = Tag(name=name, type=tag_type)
            session.add(tag)
            tag_map[name] = tag

        session.flush()

        food_map = {}
        for idx, row in enumerate(food_rows, start=1):
            name = row["名称"] or f"未命名菜品{idx}"
            category = category_map.get(row["分类"])
            if category is None:
                raise ValueError(f"菜品「{name}」的分类「{row['分类']}」不存在")

            tag_names = [t for t in row["标签"].replace("；", ";").replace("、", ";").split(";") if t]
            unknown = [t for t in tag_names if t not in tag_map]
            if unknown:
                raise ValueError(f"菜品「{name}」使用了未定义的标签：{unknown}")

            food = Food(
                name=name,
                category_id=category.category_id,
                price_min=_parse_price(row["最低价"], name, "最低价"),
                price_max=_parse_price(row["最高价"], name, "最高价"),
                taste=row["口味"],
                business_hours=row["营业时间"],
                location=row["位置"],
                distance=_parse_int(row["距离"], name, "距离") if row["距离"] else None,
                image_url=f"/static/images/food_{idx}.jpg",
                description=row["描述"] or f"{name}，位于{row['位置']}。",
                status=1,
                created_at=datetime.now(),
            )
            food.tags = [tag_map[t] for t in tag_names]
            session.add(food)
            food_map[name] = food

        session.flush()

        for row in rating_rows:
            food = food_map.get(row["美食名称"])
            if food is None:
                raise ValueError(f"seed_ratings.csv 中的菜品「{row['美食名称']}」不存在")
            session.add(
                Rating(
                    user_id=_parse_int(row["用户序号"], row["美食名称"], "用户序号"),
                    food_id=food.food_id,
                    score=_parse_int(row["分数"], row["美食名称"], "分数"),
                    created_at=datetime.now(),
                )
            )

        for row in comment_rows:
            food = food_map.get(row["美食名称"])
            if food is None:
                raise ValueError(f"seed_comments.csv 中的菜品「{row['美食名称']}」不存在")
            content = row["内容"]
            if not content:
                raise ValueError(f"菜品「{row['美食名称']}」有一条空评论")
            session.add(
                Comment(
                    user_id=_parse_int(row["用户序号"], row["美食名称"], "用户序号"),
                    food_id=food.food_id,
                    content=content,
                    status=1,
                    created_at=datetime.now(),
                )
            )

        session.commit()
        print(f"数据库初始化完成：{Config.SQLALCHEMY_DATABASE_URI}")
        print(
            f"用户 {len(user_rows)} 个，分类 {len(category_names)} 个，"
            f"标签 {len(tag_types)} 个，美食 {len(food_rows)} 条，"
            f"评分 {len(rating_rows)} 条，评论 {len(comment_rows)} 条"
        )
        print(f"数据来源：{SEED_FOODS}")
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    os.makedirs(DATA_DIR, exist_ok=True)
    init_database()
