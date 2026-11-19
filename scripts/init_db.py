# -*- coding: utf-8 -*-
"""初始化 SQLite 数据库并写入演示数据。

用法（在项目根目录执行）：
    python scripts/init_db.py
"""
import os
import sys
from datetime import datetime

# 让脚本能够导入 app 包
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import Config, DATA_DIR  # noqa: E402
from app.extensions import init_engine  # noqa: E402
from app.models import Base, Category, Food, Rating, Tag  # noqa: E402

CATEGORIES = ["面食", "米饭快餐", "小吃", "饮品", "甜品"]

# (标签名, 标签类型)
TAGS = [
    ("清淡", "口味"),
    ("重口", "口味"),
    ("可素", "饮食"),
    ("低卡", "热量"),
    ("高蛋白", "营养"),
]

# (名称, 分类, 最低价, 最高价, 口味, 营业时间, 位置, 距离m, 标签)
FOODS = [
    ("潮汕牛肉粿条", "面食", 15, 25, "清淡", "10:00-21:00", "三餐食堂 2 楼", 350, ["清淡", "高蛋白"]),
    ("重庆小面", "面食", 12, 20, "重口", "10:30-21:30", "南门美食街", 1200, ["重口"]),
    ("兰州拉面", "面食", 15, 22, "清淡", "09:00-21:00", "三餐食堂 1 楼", 300, ["清淡", "高蛋白"]),
    ("黄焖鸡米饭", "米饭快餐", 18, 28, "重口", "10:00-21:00", "南门美食街", 1100, ["重口"]),
    ("广式烧腊饭", "米饭快餐", 20, 30, "清淡", "10:30-20:30", "南门美食街", 1150, ["高蛋白"]),
    ("沙县拌面", "小吃", 8, 15, "清淡", "07:00-20:00", "北门小吃街", 900, ["清淡", "可素"]),
    ("手抓饼", "小吃", 6, 12, "重口", "07:00-22:00", "北门小吃街", 850, ["重口"]),
    ("柠檬茶", "饮品", 8, 15, "清淡", "11:00-22:00", "图书馆旁便利店", 200, ["低卡"]),
    ("鲜榨果汁", "饮品", 10, 18, "清淡", "10:00-21:00", "北门小吃街", 950, ["低卡", "可素"]),
    ("双皮奶", "甜品", 10, 18, "清淡", "12:00-22:00", "南门美食街", 1180, ["可素"]),
    ("杨枝甘露", "甜品", 15, 25, "清淡", "12:00-22:00", "南门美食街", 1200, ["可素"]),
    ("麻辣烫", "小吃", 15, 30, "重口", "11:00-22:00", "北门小吃街", 880, ["重口", "可素"]),
]

# 演示评分：(美食名称, [分数...])
RATINGS = {
    "潮汕牛肉粿条": [5, 5, 4, 5],
    "重庆小面": [4, 5, 4, 4, 5],
    "兰州拉面": [4, 4, 5],
    "黄焖鸡米饭": [5, 4, 4],
    "广式烧腊饭": [5, 5, 5, 4],
    "沙县拌面": [4, 3, 4],
    "手抓饼": [4, 4],
    "柠檬茶": [5, 4],
    "麻辣烫": [4, 5, 3],
}


def init_database():
    """建表并写入演示数据。"""
    engine = init_engine(Config.SQLALCHEMY_DATABASE_URI)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    db = init_engine(Config.SQLALCHEMY_DATABASE_URI)
    from sqlalchemy.orm import sessionmaker

    Session = sessionmaker(bind=db)
    session = Session()
    try:
        category_map = {}
        for name in CATEGORIES:
            category = Category(name=name)
            session.add(category)
            category_map[name] = category

        tag_map = {}
        for name, tag_type in TAGS:
            tag = Tag(name=name, type=tag_type)
            session.add(tag)
            tag_map[name] = tag

        session.flush()

        food_map = {}
        for idx, item in enumerate(FOODS, start=1):
            name, category_name, price_min, price_max, taste, hours, location, distance, tags = item
            food = Food(
                name=name,
                category_id=category_map[category_name].category_id,
                price_min=price_min,
                price_max=price_max,
                taste=taste,
                business_hours=hours,
                location=location,
                distance=distance,
                image_url=f"/static/images/food_{idx}.jpg",
                description=f"{name}，位于{location}，人均 {price_min}-{price_max} 元。",
                status=1,
                created_at=datetime.now(),
            )
            food.tags = [tag_map[t] for t in tags]
            session.add(food)
            food_map[name] = food

        session.flush()

        for name, scores in RATINGS.items():
            food = food_map.get(name)
            if food is None:
                continue
            for user_id, score in enumerate(scores, start=1):
                session.add(
                    Rating(
                        user_id=user_id,
                        food_id=food.food_id,
                        score=score,
                        created_at=datetime.now(),
                    )
                )

        session.commit()
        print(f"数据库初始化完成：{Config.SQLALCHEMY_DATABASE_URI}")
        print(f"分类 {len(CATEGORIES)} 个，标签 {len(TAGS)} 个，美食 {len(FOODS)} 条")
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    os.makedirs(DATA_DIR, exist_ok=True)
    init_database()
