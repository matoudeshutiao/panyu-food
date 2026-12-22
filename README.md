# 番禺食光 · 校园美食推荐系统

暨南大学番禺校区校园美食推荐系统。

本项目是软件工程课程设计的编码实践，基于实验4、实验5的设计，
目前已实现美食、用户、推荐、评分评论、收藏、浏览历史与管理后台七个模块的分层代码、
RESTful 接口、网页界面与单元测试。

## 功能特性

- 美食分页列表：支持分类、健康标签、关键词、价格区间筛选与排序，搜索结果标题关键词高亮
- 美食详情：含分类、标签、营业时间、位置与评分统计，底部展示「相关推荐」与「同商家其他菜品」
- 分类 / 标签字典接口
- 用户注册、登录与 JWT 鉴权（密码哈希存储），支持登录后修改邮箱与密码
- 一键推荐「今天吃什么」：按当前标签随机推荐一条上架美食，附推荐理由
- 个性化推荐「为你推荐」：根据收藏、评分与浏览历史提取标签偏好，排除已评菜品后排序（需登录）
- AI 美食助手：右下角悬浮对话窗，按口味/预算/偏好推荐；配置 OpenAI 兼容接口后调用大模型，未配置或调用失败自动回退本地规则版
- 评分与评论：登录后可评 1-5 星（重复提交即修改）、发表与删除评论；评论分页展示并拦截敏感词；「我的评论」页集中管理自己发过的评论
- 收藏：收藏 / 取消收藏，以及「我的收藏」页面
- 浏览历史：登录后访问详情自动记录，支持最近浏览与一键清空
- 饮食偏好：设置喜欢的标签、素食与忌口标签；「为你推荐」优先展示喜欢的标签并排除忌口，随机推荐同样过滤（需登录）
- 管理后台：数据统计与图表（分类分布、评分排行）、美食新增 / 编辑 / 上下架、用户禁用 / 启用、评论隐藏 / 恢复 / 删除、美食与评论 CSV 导出
- 网页界面：列表、详情、登录注册、我的收藏、浏览历史、管理后台
- 评分平均分通过评分模块接口获取（演示模块间接口调用）
- 单元测试覆盖核心业务逻辑与页面路由，不依赖真实数据库
- 演示数据以 CSV 维护，可直接用 Excel 编辑

## 目录结构

```
panyu-food/
├── app/
│   ├── __init__.py            # 应用工厂：初始化数据库、注册蓝图
│   ├── config.py              # 全局配置（SQLite 路径等）
│   ├── extensions.py          # 数据库引擎与会话管理
│   ├── models/                # 实体层：User、Food、Category、Tag、Rating、Comment、Favorite、History、UserPreference
│   ├── repositories/          # 数据访问层：封装 SQL 查询
│   ├── services/              # 业务逻辑层：美食、用户、推荐、评分评论、收藏、管理
│   ├── api/                   # 接口层：美食、认证、推荐、评论、收藏
│   ├── web/                   # 表现层：页面路由
│   ├── templates/             # 页面模板（Jinja2）
│   └── static/                # 样式与脚本
├── data/
│   ├── seed_foods.csv         # 菜品数据（可用 Excel 编辑）
│   ├── seed_tags.csv          # 健康标签
│   ├── seed_ratings.csv       # 演示评分
│   ├── seed_comments.csv      # 演示评论
│   ├── seed_users.csv         # 演示用户
│   └── panyu_food.db          # 运行后生成，不提交
├── scripts/
│   └── init_db.py             # 建表并导入 CSV 数据
├── tests/
│   ├── test_food_service.py   # 美食业务逻辑
│   ├── test_user_service.py   # 用户业务逻辑
│   ├── test_auth_api.py       # 认证接口
│   ├── test_recommend_service.py / test_recommend_api.py  # 推荐模块
│   ├── test_comment_service.py / test_comment_api.py      # 评分评论
│   ├── test_favorite_service.py / test_favorite_api.py    # 收藏
│   ├── test_history_service.py / test_history_api.py      # 浏览历史
│   ├── test_personalized_service.py / test_personalized_api.py  # 个性化推荐
│   ├── test_ai_api.py         # AI 美食助手（规则版 + mock 大模型）
│   ├── test_preference_service.py / test_preference_api.py      # 饮食偏好
│   ├── test_admin_service.py / test_admin_views.py        # 管理后台
│   └── test_web_views.py      # 页面路由
├── run.py                     # 开发环境启动入口
├── requirements.txt
└── README.md
```

## 环境要求

- Python 3.10 及以上
- Flask 3.x
- SQLAlchemy 2.x
- SQLite（Python 内置 `sqlite3` 即可，无需额外安装服务）

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 初始化数据库

```bash
python scripts/init_db.py
```

执行后会在 `data/` 目录下生成 `panyu_food.db`，并导入 `data/` 下的五个 CSV：

| 文件 | 内容 |
|------|------|
| `seed_foods.csv` | 菜品（名称、分类、价格、口味、营业时间、位置、距离、标签、描述） |
| `seed_tags.csv` | 健康标签及其类型 |
| `seed_ratings.csv` | 演示评分 |
| `seed_comments.csv` | 演示评论 |
| `seed_users.csv` | 演示用户（密码会自动哈希后入库） |

演示账号：`student / 123456`（学生）、`admin / 123456`（管理员）。

> ⚠️ `init_db.py` 会**先删除所有表再重建**，页面上注册的账号、发表的评论都会清空。
> 修改菜品只需编辑 CSV 后重新执行，无需改代码；只想补数据可手工在管理端操作。
> 标签列用分号分隔多个标签，例如 `清淡;高蛋白`。
> 已有旧数据库时启动应用会自动补齐新增列（如 `user.status`），无需重新初始化。

### 3. 启动服务

```bash
python run.py
```

- 网页：<http://127.0.0.1:5000/>
- 美食详情：<http://127.0.0.1:5000/foods/1>
- 接口：<http://127.0.0.1:5000/api/foods>

### 4. 运行测试

```bash
python -m unittest discover -s tests -v
```

### 5. 持续集成

仓库已配置 GitHub Actions（`.github/workflows/tests.yml`）：向 `main` / `dev` 推送或提交 PR 时，
自动在 Ubuntu + Python 3.10 环境安装依赖并运行全部测试，结果可在仓库 Actions 页面查看。

### 6. 配置 AI 美食助手（可选）

不配置也能用（自动走本地规则版推荐）。想接大模型时，启动前设置环境变量（OpenAI 兼容接口均可）：

| 变量 | 说明 | 示例 |
|------|------|------|
| `PANYU_AI_KEY` | API Key；填 `rule` 强制使用本地规则版 | `sk-xxxx` |
| `PANYU_AI_BASE` | 接口地址，默认 DeepSeek | `https://api.deepseek.com/v1` |
| `PANYU_AI_MODEL` | 模型名，默认 `deepseek-flash` | `deepseek-flash` |

若未设置 `PANYU_AI_KEY`，但本机 Claude Code 的配置（`~/.claude/settings.json`）使用的是 DeepSeek，
系统会自动复用同一把密钥，无需重复填写。

## 页面说明

| 路径 | 页面 | 功能 |
|------|------|------|
| `/` | 美食列表 | 卡片展示、搜索筛选、排序分页、「为你推荐」与「今天吃什么」随机推荐弹窗 |
| `/foods/<id>` | 美食详情 | 价格评分、标签、营业信息、简介、评分评论、收藏按钮、相关推荐 |
| `/favorites` | 我的收藏 | 收藏过的上架美食（需登录） |
| `/history` | 浏览历史 | 最近浏览的美食（需登录），支持清空 |
| `/my-comments` | 我的评论 | 自己发表过的评论（含已隐藏），可删除（需登录） |
| `/settings` | 偏好设置 | 素食与忌口标签、个人资料（修改邮箱）、修改密码（需登录） |
| `/login` | 登录 | 登录成功后导航栏显示用户名 |
| `/register` | 注册 | 用户名至少 3 字符，密码至少 6 字符 |
| `/admin` | 管理后台 | 统计图表、美食新增/编辑/上下架、用户管理、评论隐藏/恢复/删除、CSV 导出（仅管理员） |

页面由 Jinja2 服务端渲染，直接调用各模块 Service，与接口层共用同一套业务逻辑。
样式位于 `app/static/css/style.css`，随机推荐脚本位于 `app/static/js/recommend.js`。

## API 说明

统一响应格式：

```json
{ "code": 0, "message": "ok", "data": ... }
```

`code = 0` 表示成功，非 0 为错误码。

### 用户认证

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/auth/register` | POST | 注册：`{username, password, email?}`，成功返回 201 |
| `/api/auth/login` | POST | 登录：`{username, password}`，返回 `{token, user}` |
| `/api/user/profile` | GET | 需要请求头 `Authorization: Bearer <token>` |
| `/api/user/password` | PUT | 修改密码：`{old_password, new_password}`，需登录 |
| `/api/user/email` | PUT | 修改邮箱：`{email}`，校验格式与唯一性，需登录 |

错误码：1001 参数不合法、1002 用户名/邮箱已存在、1003 账号或密码错误、1004 未登录或令牌无效。

### GET /api/foods

美食列表（分页 + 多条件筛选）。

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| page | int | 否 | 页码，默认 1 |
| size | int | 否 | 每页数量，默认 10，最大 50 |
| category | int | 否 | 分类 ID |
| tag | string | 否 | 健康标签名称，如 `清淡` |
| keyword | string | 否 | 名称关键词 |
| price_min | float | 否 | 价格下限 |
| price_max | float | 否 | 价格上限 |
| sort | string | 否 | `price_asc` / `distance_asc` / `rating_desc` |

请求示例：

```
GET /api/foods?page=1&size=5&tag=清淡&price_max=25&sort=price_asc
```

响应示例：

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "page": 1,
    "size": 5,
    "total": 2,
    "list": [
      {
        "food_id": 3,
        "name": "兰州拉面",
        "category_id": 1,
        "price_min": 15.0,
        "price_max": 22.0,
        "distance": 300.0,
        "tags": ["清淡", "高蛋白"],
        "avg_rating": 4.3
      }
    ]
  }
}
```

### GET /api/foods/{food_id}

美食详情。不存在或已下架时返回 `404` 与 `code=4004`。

响应示例：

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "food_id": 1,
    "name": "潮汕牛肉粿条",
    "category": "面食",
    "price_min": 15.0,
    "price_max": 25.0,
    "taste": "清淡",
    "business_hours": "10:00-21:00",
    "location": "三餐食堂 2 楼",
    "distance": 350.0,
    "tags": ["清淡", "高蛋白"],
    "avg_rating": 4.8,
    "rating_count": 4,
    "description": "潮汕牛肉粿条，位于三餐食堂 2 楼，人均 15-25 元。"
  }
}
```

### GET /api/categories

返回全部美食分类。

### GET /api/tags

返回全部健康标签。

### GET /api/recommend

一键随机推荐，参数 `tag` 可选。无候选时返回 `404` 与 `code=4004`。

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "food": { "food_id": 7, "name": "手抓饼", "price_min": 6.0, "price_max": 12.0,
              "distance": 850.0, "tags": ["重口"], "avg_rating": 4.0 },
    "reason": "评分较高"
  }
}
```

### GET /api/recommend/personalized

个性化推荐，需要请求头 `Authorization: Bearer <token>`。参数 `limit` 默认 6、最大 20；
用户没有任何收藏、评分或浏览记录时返回空列表。

每个推荐项是美食摘要，并附带 `matched_tags`（命中的偏好标签）与 `reason`（推荐理由）。
命中规则：收藏每个标签 +2，浏览 +1，评分按（分数 − 3）加权，最终得分再叠加平均分的一半。

### POST /api/ai/chat

AI 美食助手对话（右下角悬浮窗调用）。请求体 `{message, history?}`；登录用户（Cookie 或 Bearer）会自动应用其偏好。
返回 `data.answer`、`data.source`（`ai` 或 `rule`）与 `data.foods`。

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "answer": "按你的要求（清淡、10元以内），给你推荐：…",
    "source": "rule",
    "foods": [{ "food_id": 12, "name": "煎蛋", "price_min": 2.5, "price_max": 2.5, "tags": ["清淡", "可素"], "avg_rating": 5.0 }]
  }
}
```

未配置 `PANYU_AI_KEY` 或大模型请求失败时，`source` 为 `rule`，由本地规则按标签、价格、关键词与偏好打分推荐。

### 评分与评论

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/foods/<id>/rating` | POST | 评分：`{score: 1-5}`，需登录；重复提交即修改 |
| `/api/foods/<id>/comments` | POST | 发表评论：`{content}`，需登录，最多 500 字 |
| `/api/foods/<id>/comments` | GET | 评论分页列表（公开，参数 `page`、`size`，仅返回正常状态） |
| `/api/comments/<cid>` | DELETE | 删除评论：本人或管理员，需登录 |
| `/api/user/comments` | GET | 当前用户发表的评论（含已隐藏），需登录 |

错误码：2001 参数不合法、2002 美食不存在或已下架、2003 评论不存在、2004 无权操作、2005 包含敏感词。

### 收藏

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/foods/<id>/favorite` | POST | 收藏（幂等），需登录 |
| `/api/foods/<id>/favorite` | DELETE | 取消收藏，需登录 |
| `/api/user/favorites` | GET | 我的收藏列表，需登录 |

错误码：3002 美食不存在或已下架、3003 尚未收藏。

### 管理端数据导出

登录管理员后在后台点击「导出美食 CSV」「导出评论 CSV」，浏览器直接下载
`foods_YYYYMMDD.csv` / `comments_YYYYMMDD.csv`，编码为 UTF-8 带 BOM，Excel 可直接打开。

### 饮食偏好

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/user/preferences` | GET | 读取当前用户偏好，需登录 |
| `/api/user/preferences` | PUT | 保存偏好：`{vegan: bool, avoid_tags: [标签名], like_tags: [标签名]}`，需登录 |

登录用户调用 `/api/recommend` 时，服务端会读取偏好并过滤候选（素食要求带「可素」标签）。

### 浏览历史

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/foods/<id>/history` | POST | 记录一次浏览（同一菜品只更新时间），需登录 |
| `/api/user/history` | GET | 最近浏览列表（默认 20 条），需登录 |
| `/api/user/history` | DELETE | 清空浏览历史，需登录 |

## 分层设计说明

```
API 层（food_api.py）
    ↓ 调用
Service 层（food_service.py）—— 参数校验、组装返回数据
    ↓ 调用
Repository 层（food_repository.py / rating_repository.py）—— 构造查询
    ↓
SQLAlchemy ORM → SQLite
```

设计要点：

1. **依赖注入**：各 Service 在构造时接收仓库实例，测试时可替换为内存数据库。
2. **模块间接口调用**：美食模块和推荐模块通过 `RatingRepository` 获取平均分，
   评分评论模块通过 `FoodRepository` 校验菜品状态，不跨模块直接查表。
3. **单一职责**：接口层只做参数解析，服务层只做业务规则，仓库层只做数据访问。
4. **页面与接口共用服务**：`web/views.py` 与 `api/*.py` 调用同一批 Service，
   表单提交走页面路由，第三方调用走 REST 接口，业务规则只写一份。

## 编码规范

- 遵循 PEP 8：4 空格缩进、行宽不超过 100 字符、模块与函数之间空两行
- 命名规范：类名用大驼峰（`FoodService`），函数与变量用小写下划线（`find_by_conditions`）
- 注释规范：每个模块、类、公开方法均写文档字符串；关键业务规则加中文行内注释
- 错误处理：对外统一返回 `code/message/data` 结构，异常不直接暴露给前端

## 提交规范

提交信息采用 `类型(范围): 描述` 格式：

| 类型 | 含义 |
|------|------|
| feat | 新功能 |
| fix | 缺陷修复 |
| docs | 文档变更 |
| test | 测试相关 |
| refactor | 重构 |
| chore | 构建、依赖等杂项 |

示例：`feat(food): 实现美食列表分页与多条件筛选`

## 后续计划

- 部署上线（使用环境变量覆盖 `PANYU_SECRET_KEY`）
