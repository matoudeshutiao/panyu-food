# -*- coding: utf-8 -*-
"""接口验收演示脚本（集成测试截图用）。

使用前先在项目根目录启动服务：
    python run.py
然后在另一个终端执行：
    python scripts/demo_api.py
"""
import requests

BASE = "http://127.0.0.1:5000"


def show(name, resp):
    """打印一行调用结果，方便截图。"""
    try:
        body = resp.json()
        code = body.get("code")
        message = body.get("message")
    except ValueError:
        code = message = "非 JSON"
    print(f"[{name}] HTTP {resp.status_code} | code={code} | {message}")


def main():
    print("=" * 56)
    print("番禺食光 · 接口验收演示")
    print("=" * 56)

    result = requests.get(f"{BASE}/api/foods", params={"tag": "清淡"}).json()["data"]
    print(f"美食列表（标签=清淡）：共 {result['total']} 条")
    show("美食详情", requests.get(f"{BASE}/api/foods/1"))
    show("随机推荐", requests.get(f"{BASE}/api/recommend", params={"tag": "清淡"}))
    show("推荐（不存在标签）", requests.get(f"{BASE}/api/recommend", params={"tag": "不存在"}))

    show("未登录评分", requests.post(f"{BASE}/api/foods/1/rating", json={"score": 5}))

    login = requests.post(
        f"{BASE}/api/auth/login",
        json={"username": "student", "password": "123456"},
    )
    show("登录", login)
    token = login.json()["data"]["token"]
    headers = {"Authorization": f"Bearer {token}"}

    show("个人中心", requests.get(f"{BASE}/api/user/profile", headers=headers))
    show(
        "登录后评分",
        requests.post(f"{BASE}/api/foods/1/rating", json={"score": 5}, headers=headers),
    )
    show("未登录收藏", requests.post(f"{BASE}/api/foods/1/favorite"))
    print("=" * 56)


if __name__ == "__main__":
    main()
