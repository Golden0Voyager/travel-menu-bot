# Travel Menu Bot — 移动端平台扩展设计文档

> 状态：Phase 1 ✅ 已完成（2026-05-18）| Phase 2 ✅ 已完成（2026-05-18）| Phase 3 ✅ 已完成（2026-05-18）| Phase 5 ✅ 已完成（2026-05-18）| 微信登录 ✅ 已完成（2026-05-18）| 后端基础设施补全 ✅ 已完成（2026-05-18）：CORS、OpenAPI、render.yaml、收藏/消费记录表、User Profile CRUD、菜品交互 API | Phase 4 待开发（Flutter 客户端）  
> 决策：方案 B（统一后端重构）  

---

## 1. 背景与目标

当前产品为 WhatsApp 机器人，用户通过 Twilio 发送菜单照片，后端（FastAPI + SQLite + Gemini）完成 OCR → 翻译 → 过敏原研判。目标是在**保留 WhatsApp 渠道完全不变（功能、体验、数据）**的前提下，新增 iOS / Android 原生应用入口，两端共享同一套用户数据、菜单历史、消费记录。

---

## 2. 架构决策

### 2.1 方案选择

| 方案 | 简述 | 选择 |
|---|---|---|
| A — 最小侵入 BFF | 保留 `main.py` 不动，旁边新增 `api/` REST 路由 | ❌ 长期债务高 |
| B — 统一后端重构 | 重构 `main.py` 为统一入口，Twilio 和移动端是平行路由 | ✅ 选定 |
| C — 独立服务 | WhatsApp 与移动端各一个服务，共享 SQLite 文件 | ❌ 文件锁竞争严重 |

**选择方案 B 的理由**：

1. **代码一致性**：业务逻辑只写一次（限额、AI 调用、汇率），不存在 BFF 方案的重复胶水层。
2. **数据天然打通**：统一用户模型，同一手机号在 WhatsApp 和 App 看到的是同一份档案。
3. **未来扩展性**：后续新增 Telegram Bot、微信小程序等渠道，直接接入统一框架即可。
4. **可控风险**：虽然需要改动现有代码，但现有测试覆盖（`verify_bot.py`）完整，重构后跑全量测试即可验证 WhatsApp 兼容性。

### 2.2 调研佐证

**JWT 库选择**：2025 年社区主流推荐 **PyJWT** 作为 FastAPI JWT 认证的核心库。安全最佳实践要求：
- 解码时必须显式传入 `algorithms` 白名单，禁止 `alg=none` 攻击；
- Token 中必须包含 `sub`（用户标识）、`exp`（过期时间）、`iat`（签发时间）、`aud`（受众）、`iss`（签发者）；
- 密钥从环境变量读取，规划 `kid` 轮换机制。

> 来源：[Python JWT Security Best Practices for Safer APIs in 2025](https://www.techbuddies.io/2026/03/02/python-jwt-security-best-practices-for-safer-apis-in-2025/)

**SQLite 主键迁移策略**：SQLite 不支持 `ALTER TABLE ... DROP PRIMARY KEY` 或 `ALTER TABLE ... ADD PRIMARY KEY`。修改主键的唯一安全方式是**表重建（Table Recreation）**：
1. `PRAGMA foreign_keys = OFF`
2. 创建新表（含新主键结构）
3. `INSERT INTO new_table SELECT * FROM old_table`
4. 校验数据行数与抽样一致性
5. `DROP TABLE old_table`
6. `ALTER TABLE new_table RENAME TO old_table`
7. 重建索引
8. `PRAGMA foreign_keys = ON`

> 来源：[SQLite ALTER TABLE 官方文档](https://www.sqlite.org/lang_altertable.html)、[Overcoming SQLite Schema Migration Challenges](https://sqlite.work/overcoming-sqlite-schema-migration-challenges-in-web-applications/)

---

## 3. 目录结构

重构后项目目录：

```
travel_menu_bot/
├── main.py                      # 纯净入口：创建 App、注册路由、lifespan
├── config.py                    # Pydantic BaseSettings，新增 JWT_SECRET 等字段
├── database.py                  # schema 初始化 + 连接池（仍 SQLite）
├── logging_conf.py              # 不变
├── i18n.py                      # 不变
├── ai_engine.py                 # 不变
├── renderer.py                  # 不变
├── phrase_generator.py          # 不变
├── menu_qa.py                   # 不变
├── dish_lore.py                 # 不变
├── knowledge_base.py            # 不变
├── exchange_rate.py             # 不变
├── language_detection.py        # 不变
├── auth/
│   ├── __init__.py
│   ├── twilio_auth.py           # Twilio 签名校验依赖（从原 main.py 提取）
│   └── jwt_auth.py              # JWT Bearer 校验依赖（新增）
├── routers/
│   ├── __init__.py
│   ├── webhook.py               # Twilio WhatsApp webhook（原 main.py 的 /webhook）
│   └── mobile.py                # 移动端 REST API（全新）
├── services/
│   ├── __init__.py
│   ├── whatsapp_service.py      # WhatsApp 专属交互逻辑（命令解析、TwiML）
│   ├── mobile_service.py        # 移动端专属逻辑（JSON 响应构造）
│   └── shared_core.py           # 共享核心：限额检查、AI 调用、菜单上下文、汇率
├── models/
│   └── schemas.py               # Pydantic 请求/响应模型（前后端契约）
├── migrations/
│   └── 001_user_profiles_pk.sql # 主键迁移脚本
└── verify_bot.py                # 测试文件（更新以适应重构后的接口）
```

**分层原则**：
- `routers/` 只负责 HTTP 层（验签、参数提取、调用 service、返回 Response）。
- `services/` 只负责业务逻辑，**不感知** HTTP。
- `whatsapp_service.py` 和 `mobile_service.py` 共享 `shared_core.py` 的限额、AI 调用、汇率查询等逻辑。

---

## 4. 数据库 Schema

### 4.1 现有表重构

`user_profiles` 主键从 `whatsapp_id` 改为自增 ID，兼容多渠道：

```sql
CREATE TABLE user_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    phone_number TEXT UNIQUE,               -- 手机号（打通 WhatsApp / App）
    whatsapp_id TEXT UNIQUE,                -- 保留，Twilio 场景专用
    auth_provider TEXT DEFAULT 'whatsapp',  -- whatsapp / apple / google
    provider_user_id TEXT,                  -- Apple/Google 的 sub
    target_language TEXT DEFAULT 'zh',
    allergen_list TEXT,
    state TEXT DEFAULT 'idle',
    daily_usage_count INTEGER DEFAULT 0,
    last_reset_date DATE,
    last_interaction TIMESTAMP,
    ui_language TEXT DEFAULT 'en',
    home_currency TEXT DEFAULT 'USD',
    destination_country TEXT,
    disliked_ingredients TEXT,
    liked_flavors TEXT
);

CREATE INDEX idx_user_phone ON user_profiles(phone_number);
CREATE INDEX idx_user_whatsapp ON user_profiles(whatsapp_id);
CREATE INDEX idx_user_provider ON user_profiles(provider_user_id);
```

**迁移策略**：
1. 按 SQLite 官方表重建流程执行；
2. 现有数据的 `whatsapp_id` 复制到 `phone_number`；
3. `auth_provider` 全部默认填 `'whatsapp'`；
4. `provider_user_id` 留空（仅移动端用户填写）。

`dish_knowledge` 表完全不变。

### 4.2 新增表（为未来扩展预留）

```sql
-- 菜单解析会话
CREATE TABLE menu_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES user_profiles(id),
    image_url TEXT,                         -- 图片存储路径/URL
    image_type TEXT,                        -- menu / dish / bill
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    raw_response TEXT                       -- Gemini 原始 JSON（调试/审计）
);

CREATE INDEX idx_menu_sessions_user ON menu_sessions(user_id);

-- 解析出的菜品（一条 menu_session 对应多条 dish）
CREATE TABLE menu_dishes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES menu_sessions(id),
    seq INTEGER,
    original_number TEXT,
    original_name TEXT NOT NULL,
    translated_name TEXT,
    safety TEXT,                            -- safe / caution / unsafe
    safety_reason TEXT,
    attributes TEXT,                        -- JSON 数组（如 ["Halal", "GF"]）
    allergens TEXT,                         -- JSON 数组（如 ["Peanut", "Shellfish"]）
    spice_level INTEGER DEFAULT 0,
    price_original TEXT,
    price_converted TEXT,
    is_top_pick INTEGER DEFAULT 0
);

CREATE INDEX idx_menu_dishes_session ON menu_dishes(session_id);

-- 用户收藏
CREATE TABLE favorites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES user_profiles(id),
    dish_id INTEGER NOT NULL REFERENCES menu_dishes(id),
    note TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, dish_id)
);

-- 消费记录
CREATE TABLE orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES user_profiles(id),
    session_id INTEGER REFERENCES menu_sessions(id),
    dish_name TEXT,
    restaurant_name TEXT,
    price_original TEXT,
    price_converted TEXT,
    currency TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    note TEXT
);

CREATE INDEX idx_orders_user ON orders(user_id);
```

---

## 5. 认证体系

### 5.1 Twilio Webhook（不变）

```
Header: X-Twilio-Signature
→ verify_twilio_signature() 依赖（auth/twilio_auth.py）
→ 从 Form 字段 From 提取 whatsapp_id
→ 查 user_profiles.whatsapp_id
```

### 5.2 移动端 JWT 流程

```
1. 用户 Apple/Google Sign-In → 拿到 id_token
2. POST /api/v1/auth/login
   Body: { "id_token": "...", "provider": "apple" }
3. 后端验签（调用 Apple/Google 公钥端点）
4. 查找/创建 user_profiles 记录
   - 新用户：INSERT，返回新 id
   - 老用户（已绑定手机号）：UPDATE provider_user_id
5. 签发 JWT（PyJWT）
   Payload: { "sub": user_id, "exp": now+7d, "iat": now, "aud": "travel-menu", "iss": "tmb-api" }
6. 返回 { "access_token": "jwt", "refresh_token": "jwt", "user": { ... } }
7. 后续请求 Header: Authorization: Bearer <access_token>
```

### 5.3 手机号绑定（打通 WhatsApp 数据）

```
POST /api/v1/auth/bind-phone
Header: Bearer <jwt>
Body: { "phone_number": "+86138..." }

→ 后端生成 6 位验证码，通过 Twilio Verify 发送 SMS
→ 用户收到后 POST /api/v1/auth/verify-code
→ 校验成功后更新 user_profiles.phone_number
→ 如果该 phone_number 已有 WhatsApp 记录（auth_provider='whatsapp'）：
   - 合并策略：以 WhatsApp 记录为基准，App 记录的数据（如过敏原设置）覆盖空字段
   - 删除重复的 App 记录，保留 WhatsApp 记录的 id 作为统一用户 ID
```

---

## 6. 移动端 REST API 规范

### 6.1 认证

| 方法 | 路径 | 请求体 | 响应 |
|---|---|---|---|
| POST | `/api/v1/auth/login` | `{ "id_token": str, "provider": "apple" \| "google" }` | `{ access_token, refresh_token, user }` |
| POST | `/api/v1/auth/refresh` | `{ "refresh_token": str }` | `{ access_token, refresh_token }` |
| POST | `/api/v1/auth/bind-phone` | `{ "phone_number": str }` | `{ message: "验证码已发送" }` |
| POST | `/api/v1/auth/verify-code` | `{ "phone_number": str, "code": str }` | `{ success: bool }` |

### 6.2 用户资料

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/v1/user/profile` | 获取完整资料（过敏原、货币、语言、目的地等） |
| PUT | `/api/v1/user/profile` | 更新资料字段 |
| DELETE | `/api/v1/user/profile` | 注销/删除所有个人数据（GDPR/PDP 合规） |

### 6.3 菜单分析

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/v1/menu/analyze` | 上传图片（multipart/form-data），返回任务 ID。后台异步调用 Gemini，客户端轮询结果。 |
| GET | `/api/v1/menu/analyze/{task_id}` | 轮询分析结果（`pending` / `done` / `failed`） |
| GET | `/api/v1/menu/history` | 历史菜单列表（分页，`limit`/`offset`） |
| GET | `/api/v1/menu/{session_id}` | 单条菜单详情（含菜品列表、图片、创建时间） |

**图片存储策略（MVP 决策）**：`menu_sessions.image_url` 字段预留，但 **MVP 阶段不持久化存储原图**。原因：
1. Render 免费/低价层的磁盘是 ephemeral，重启丢失；接入 S3/Cloudinary 增加部署复杂度。
2. 用户核心需求是"翻译结果"，不是"回看原图"。
3. 减少隐私合规风险（图片不含 PII，但少存一张是一张）。

Gemini 分析所需图片以 `bytes` 形式直接传入 `ai_engine.analyze_visual()`，不落地磁盘。`menu_sessions.raw_response` 保存完整 JSON，足以重建所有展示信息。后续如需要"回看原图"功能，再接入 Cloudinary/S3。

**异步分析状态管理**：`POST /api/v1/menu/analyze` 校验限额后，在 `menu_sessions` 插入一条 `status='pending'` 记录，然后通过 FastAPI `BackgroundTasks` 启动分析。分析完成后更新为 `status='done'` 并填充 `raw_response`。客户端轮询 `GET /api/v1/menu/analyze/{task_id}` 获取 `status`。进程重启后，未完成的 `pending` 任务视为 `failed`，客户端提示"请重新上传"。

### 6.4 菜品交互

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/v1/dishes/{id}/order` | 生成点餐话术（复用 `phrase_generator.py`） |
| GET | `/api/v1/dishes/{id}/lore` | 菜品背景介绍（复用 `dish_lore.py`） |
| POST | `/api/v1/dishes/{id}/favorite` | 收藏菜品 |
| DELETE | `/api/v1/dishes/{id}/favorite` | 取消收藏 |
| GET | `/api/v1/dishes/favorites` | 我的收藏列表 |

### 6.5 消费记录

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/v1/orders` | 手动记一笔消费 |
| GET | `/api/v1/orders` | 消费记录列表（分页） |
| DELETE | `/api/v1/orders/{id}` | 删除记录 |

---

## 7. 移动端技术栈

### 7.1 推荐：Flutter（跨平台）

| 维度 | Flutter | 原生（SwiftUI + Jetpack Compose） |
|---|---|---|
| 开发效率 | 一套代码双端，MVP 最快（3-4 周） | 两套代码，人力翻倍 |
| 相机/图片 | `image_picker` + `camera` 插件成熟稳定 | 原生体验更好，但开发量大 |
| 图片压缩/处理 | 基础处理在客户端，复杂处理放服务端 | 本地处理更快 |
| 长期维护 | 一套 UI 逻辑，两端行为一致 | 容易不同步 |
| 性能 | 95% 场景无感知差异 | 极致动画/复杂 UI 更流畅 |
| 招聘/外包 | Flutter 开发者供给充足 | iOS + Android 分别招人 |

**结论**：MVP 阶段用 Flutter。如果后续发现相机预览或实时图片处理卡顿，再考虑 iOS 端重写核心拍照页。

### 7.2 关键依赖（Flutter）

| 包 | 用途 |
|---|---|
| `image_picker` | 拍照/从相册选图 |
| `http` / `dio` | HTTP 客户端 |
| `flutter_secure_storage` | JWT Token 安全存储（Keychain/Keystore） |
| `sign_in_with_apple` | Apple Sign-In |
| `google_sign_in` | Google Sign-In |
| `flutter_localizations` | 多语言（复用后端的 30 语言 key） |

---

## 8. 迁移与部署策略

### Phase 1：后端重构（保 WhatsApp 兼容）

1. **新建目录结构**：`auth/`, `routers/`, `services/`, `models/`, `migrations/`。
2. **提取 Twilio 逻辑**：
   - `auth/twilio_auth.py`：签名校验依赖；
   - `routers/webhook.py`：原 `main.py` 的 `/webhook` 路由；
   - `services/whatsapp_service.py`：命令解析、TwiML 构造、菜单上下文管理。
3. **提取共享逻辑**：
   - `services/shared_core.py`：限额检查（`check_and_reserve_usage`）、AI 调用（`analyze_visual`）、汇率查询。
4. **数据库迁移**：
   - 执行 `migrations/001_user_profiles_pk.sql`，按 SQLite 官方表重建流程迁移；
   - 所有数据库操作函数从按 `whatsapp_id` 查找改为按 `user_id`（内部）或 `whatsapp_id`（Twilio 入口）查找。
5. **验证**：跑全量 `verify_bot.py`，确保所有 WhatsApp 命令（allergy、lang、currency、order、tell、location、dislike、like 等）100% 通过。

> **Phase 1 完成状态（2026-05-18）**：> - ✅ `auth/`、`routers/`、`services/` 目录已创建
> - ✅ `user_profiles` 主键迁移为 `id AUTOINCREMENT`，`whatsapp_id` 保留 `UNIQUE`
> - ✅ `main.py` 精简为纯净入口，735 项测试全量通过
> - ✅ `pyjwt` 依赖与 JWT 配置预留已就位

### Phase 2：新增移动端 API ✅ 已完成（2026-05-18）

6. ✅ 实现 `auth/jwt_auth.py`（PyJWT 签发/校验，HS256，aud/iss 校验，type 区分 access/refresh）。
7. ✅ 实现 `services/oauth_verify.py`（Apple/Google id_token RS256 验签 via JWKS）。
8. ✅ 实现 `services/mobile_service.py`（OAuth 登录、菜单分析任务管理）。
9. ✅ 实现 `models/schemas.py`（LoginRequest、TokenResponse、UserResponse、AnalyzeResponse、TaskStatusResponse）。
10. ✅ 实现 `routers/mobile.py`：
    - `POST /api/v1/auth/login`（Apple/Google id_token 验签 → JWT）；
    - `POST /api/v1/auth/refresh`（Refresh Token 换发新 Access Token）；
    - `GET /api/v1/user/profile`（JWT 认证后返回用户档案）；
    - `POST /api/v1/menu/analyze`（multipart 图片上传，BackgroundTask 异步分析）；
    - `GET /api/v1/menu/analyze/{task_id}`（轮询任务状态与结果）。
11. ✅ `main.py` 挂载 mobile router，`lifespan` 初始化 `menu_tasks` 状态池。
12. ✅ 验证：`verify_bot.py` 全量 764 项测试通过（含 29 项新增 Phase 2 测试）。

### Phase 3：数据库扩展（菜单历史持久化）✅ 已完成（2026-05-18）

13. ✅ 创建 `menu_sessions`、`menu_dishes` 表（含索引）。
14. ✅ 实现 `database.py` CRUD：`create_menu_session`、`create_menu_dish`、`get_menu_sessions_by_user`、`get_menu_session_by_id`、`get_menu_dishes_by_session`。
15. ✅ 填充 `shared_core.py`：`persist_analysis_result` 将 `VisualReport` 写入 `menu_sessions`，`image_type=MENU` 时展开写入 `menu_dishes`。
16. ✅ `menu_service.py`（WhatsApp）分析成功后调用 `persist_analysis_result`（尽力而为，失败不影响主流程）。
17. ✅ `routers/mobile.py`（移动端）异步分析完成后调用 `persist_analysis_result`。
18. ✅ 新增 REST 端点：
    - `GET /api/v1/menu/history`（返回最近 20 条 session 摘要）；
    - `GET /api/v1/menu/{session_id}`（返回完整 session + dishes 明细，含用户权限校验）。
19. ✅ 验证：`verify_bot.py` 全量 774 项测试通过（含 10 项新增 Phase 3 测试）。

### Phase 4：Flutter 客户端

12. 初始化 Flutter 项目，配置主题色、底部导航（首页、历史、设置）。
13. 实现登录页（Apple/Google Sign-In → 后端换 JWT）。
14. 实现拍照/选图 → 上传 → 结果展示页（列表 + 过敏原标签 + 价格转换）。
15. 实现设置页（过敏原、货币、语言、目的地）。
16. 实现历史菜单列表页（时间线形式）。

### Phase 5：手机号绑定打通 ✅ 已完成（2026-05-18）

17. ✅ 实现 Twilio Verify 验证码流程：
    - `POST /api/v1/auth/bind-phone` — 调用 Twilio Verify API 发送 SMS 验证码；
    - `POST /api/v1/auth/verify-code` — 校验验证码，成功后绑定手机号。
18. ✅ 实现数据合并策略（冲突时 WhatsApp 记录优先，App 数据补充空字段）：
    - `database.merge_users()` 以 WhatsApp 记录为基准，App 数据仅补充空字段（含默认值覆盖：`ui_language='en'`、`home_currency='USD'` 视为未设置）；
    - `services/mobile_service.bind_phone_to_user()` 在发现手机号已有 WhatsApp 记录时，先迁移 OAuth provider 信息，再调用合并，最后返回统一 user_id。
19. ✅ 验证：`verify_bot.py` 全量 783 项测试通过（含 9 项新增 Phase 5 测试）。

---

## 9. Git 分支策略（2026-05-18 新增）

### 分支模型

| 分支 | 用途 | Render 部署 | 保护级别 |
|---|---|---|---|
| `feat/synchronous-backgroundtasks` | **当前稳定基线**：Phase 1 完成后不再直接开发新功能 | ✅ 是 | 高 |
| `feat/mobile-api` | Phase 2 移动端 API 开发（建议从基线切出） | ❌ 否 | 中 |
| `feat/db-extension` | Phase 3 数据库扩展 | ❌ 否 | 中 |
| `main` | 长期主干，未来 Render 部署目标 | ❌ 暂否 | 高 |

### 工作流

1. **基线保护**：`feat/synchronous-backgroundtasks` 是 Render 在线服务的部署源，**禁止直接推送未经测试的代码**。
2. **新功能隔离**：每个 Phase 从基线切独立 feature 分支：
   ```bash
   git checkout feat/synchronous-backgroundtasks
   git checkout -b feat/mobile-api
   ```
3. **验证后合并**：feature 分支本地跑通 `verify_bot.py` + Postman collection 后，再合并回基线：
   ```bash
   git checkout feat/synchronous-backgroundtasks
   git merge feat/mobile-api
   ```
4. **紧急回滚**：如果合并后 Render 异常，立即 `git revert` 或 `git reset --hard` 回基线。

### 为什么不再继续在当前分支开发

- Render 自动部署触发频繁，未经验证的 Phase 2 代码（JWT、OAuth、文件上传）会直接暴露在在线环境。
- 分层重构已完成，`services/shared_core.py` 作为稳定接口层，新功能分支可以安全复用。

---

## 10. 风险与回滚策略

| 风险 | 影响 | 缓解措施 |
|---|---|---|
| 数据库迁移失败 | WhatsApp 用户数据丢失/异常 | 迁移前强制 `.dump` 备份；迁移脚本在事务中执行，失败自动回滚 |
| Twilio Webhook 回归 | WhatsApp 功能异常 | 重构后不删旧代码，先并行验证；`verify_bot.py` 全量通过后再切流量 |
| JWT 密钥泄露 | 移动端用户被冒充 | 密钥从环境变量读取，规划 `kid` 轮换；Token 有效期 7 天，支持主动吊销（refresh_token 黑名单） |
| Apple/Google Sign-In 验证失败 | 用户无法登录 App |  fallback 支持手机号验证码登录 |
| SQLite 并发瓶颈 | 高并发时写操作排队 | 早期用户量可控；写入操作尽量用 `BEGIN IMMEDIATE` + 短事务；监控 `busy_timeout` 触发频率 |

**回滚策略**：
- 保留 `feat/synchronous-backgroundtasks` 分支作为基线；
- 如果生产环境 WhatsApp 异常，立即 `git checkout` 回基线分支重新部署；
- 数据库迁移后保留备份文件 30 天。

---

## 11. 决策摘要

| 决策项 | 选择 |
|---|---|
| 架构模式 | 方案 B：统一后端重构 |
| 数据库 | SQLite 保留，重构 `user_profiles` 主键，预留 4 张新表 |
| JWT 库 | PyJWT（2025 社区主流推荐） |
| 认证方式 | Twilio 签名（WhatsApp）+ JWT（移动端） |
| 身份打通 | OAuth 登录 → 可选绑定手机号 → 数据合并 |
| 移动端框架 | Flutter（跨平台） |
| 交付节奏 | 5 个 Phase，先保后端 WhatsApp 兼容，再上移动端 |
