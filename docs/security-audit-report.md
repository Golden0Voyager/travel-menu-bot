# Travel Menu Bot — 后端安全审计报告

- **审计日期**: 2026-05-19
- **审计范围**: `feat/phase1-backend-refactor` 分支全部代码
- **审计人**: Claude Code (系统性自动化审计)
- **总计发现**: 7 项（严重 2 / 中危 5）

---

## 修复优先级总览

| 优先级 | 编号 | 问题 | 预估工时 |
|--------|------|------|----------|
| P0 | 1 | SQL 注入 — database.py 动态 SQL 拼接 | 2h |
| P0 | 2 | JWT Secret 回退导致权限提升 | 1h |
| P1 | 3 | CORS 配置过于宽松 | 30min |
| P1 | 4 | 菜单分析任务缺少用户所有权校验 | 1h |
| P1 | 5 | 管理员推送缺少限制 | 2h |
| P2 | 6 | .env.example 默认管理员弱密码 | 30min |
| P2 | 7 | 用户自由文本字段未清理 | 1h |

---

## P0 — 严重（2项）

### Finding 1: SQL 注入 — database.py 多处动态 SQL 拼接

**严重级别**: 🔴 HIGH  
**文件**: `database.py` 多处  
**置信度**: 9.5/10

#### 问题描述
多个数据库 helper 函数使用 Python f-string 拼接 SQL 的列名和结构部分。值虽用了参数化 (`?`)，但**列名和 SET 子句通过 f-string 动态拼接，未做任何校验**。

受影响的函数：
- `update_user_profile_by_id()` — `SET {assignments}`
- `upsert_user_by_provider()` — `INSERT INTO ... ({columns}) VALUES ({placeholders})`
- `merge_users()` — `SET {assignments}`
- `update_tenant()` — `SET {set_clause}`
- `update_tenant_menu_item()` — `SET {set_clause}`

#### 攻击示例
```json
// 攻击者控制请求体，传入异常 key
{
  "target_language\"; DROP TABLE user_profiles; --": "zh"
}
```
生成的 SQL：
```sql
UPDATE user_profiles SET target_language"; DROP TABLE user_profiles; -- = ?, last_interaction = ? WHERE id = ?
```

#### 修复方案
**方案 A（推荐）**: 所有动态 SQL builder 在拼接前 whitelist 允许的列名。

```python
# database.py
_ALLOWED_USER_PROFILE_COLUMNS = {
    "target_language", "allergen_list", "ui_language",
    "home_currency", "destination_country", "state",
    "disliked_ingredients", "liked_flavors",
}

def update_user_profile_by_id(user_id: int, **kwargs) -> None:
    # ...
    allowed_kwargs = {k: v for k, v in kwargs.items() if k in _ALLOWED_USER_PROFILE_COLUMNS}
    if not allowed_kwargs:
        return
    assignments = ", ".join(f"{k} = ?" for k in allowed_kwargs)
    # ...
```

**方案 B**: 使用 SQLAlchemy / query builder 替代手写动态 SQL。

#### 验证方式
1. 尝试在请求体中传入异常字段名，确认服务端返回 422 而非执行 SQL。
2. 运行 `.venv/bin/pytest verify_bot.py -q` 全量通过。

---

### Finding 2: JWT Secret 回退导致权限提升

**严重级别**: 🔴 HIGH  
**文件**: `auth/admin_auth.py:40,63`  
**置信度**: 9/10

#### 问题描述
Admin JWT 使用回退机制：`secret = settings.admin_jwt_secret or settings.jwt_secret`。若未配置 `ADMIN_JWT_SECRET`，admin token 和 mobile token 使用**同一 secret 签名**。

由于 JWT payload 是 Base64 可读的，攻击者可以：
1. 通过正常 OAuth 登录获取合法的 mobile access token
2. 解码 payload，将 `"type": "access"` 改为 `"type": "admin"`，添加 `"role": "superadmin"`
3. 用相同的 `JWT_SECRET` 重新签名
4. 调用任意 admin 端点（如删除用户、查看全部数据）

#### 修复方案
1. **移除回退逻辑**，强制 `admin_jwt_secret` 独立配置。
2. 启动时校验两者不同。

```python
# auth/admin_auth.py
def _get_admin_secret() -> str:
    secret = settings.admin_jwt_secret
    if not secret:
        raise RuntimeError("ADMIN_JWT_SECRET is required")
    if secret == settings.jwt_secret:
        raise RuntimeError("ADMIN_JWT_SECRET must be different from JWT_SECRET")
    return secret

# config.py — 启动校验
class Settings(BaseSettings):
    # ...
    @model_validator(mode="after")
    def _check_secrets(self):
        if self.admin_jwt_secret and self.admin_jwt_secret == self.jwt_secret:
            raise ValueError("ADMIN_JWT_SECRET must differ from JWT_SECRET")
        return self
```

#### 验证方式
1. 启动时不配置 `ADMIN_JWT_SECRET`，确认应用拒绝启动。
2. 配置相同 secret，确认启动报错。
3. 使用 mobile token 调用 admin 端点，确认返回 401。

---

## P1 — 中危（3项）

### Finding 3: CORS 配置过于宽松

**严重级别**: 🟠 MEDIUM  
**文件**: `main.py:72`  
**置信度**: 8.5/10

#### 问题描述
```python
CORSMiddleware(
    allow_origins=["*"],
    allow_credentials=True,
    ...
)
```
`allow_origins=["*"]` + `allow_credentials=True` 的组合允许**任意来源**携带凭据（Cookie / Authorization Header）发起跨域请求。若未来 admin dashboard 使用 cookie 认证，这将直接启用 CSRF。即使当前使用 Bearer Token，这也是严重的纵深防御缺陷。

#### 修复方案
```python
# main.py
# 生产环境使用明确的白名单
origins = settings.cors_origins.split(",") if settings.cors_origins else ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

`.env.example` 中增加：
```
# CORS 白名单，逗号分隔，生产环境必须配置
CORS_ORIGINS=https://app.yourdomain.com,https://admin.yourdomain.com
```

#### 验证方式
1. 从非白名单 origin 发起带凭据的预检请求，确认返回 403。

---

### Finding 4: 菜单分析任务缺少用户所有权校验

**严重级别**: 🟠 MEDIUM  
**文件**: `routers/mobile.py:249-264`  
**置信度**: 8/10

#### 问题描述
`GET /api/v1/menu/analyze/{task_id}` 从内存字典 `menu_tasks` 查询任务状态，**不校验该任务是否属于当前请求用户**。任意认证用户可通过猜测/获取他人的 task_id 来查看分析结果。

#### 修复方案
1. 创建任务时关联 `user_id`：
```python
# services/mobile_service.py
def create_analysis_task(tasks: dict, user_id: int) -> str:
    task_id = str(uuid.uuid4())
    tasks[task_id] = {"status": "queued", "result": None, "user_id": user_id}
    return task_id
```

2. 查询时校验所有权：
```python
# routers/mobile.py
@router.get("/menu/analyze/{task_id}", response_model=TaskStatusResponse)
async def menu_analyze_status(task_id: str, user_id: int = Depends(get_current_user_id)):
    task = get_analysis_task(menu_tasks, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.get("user_id") != user_id:
        raise HTTPException(status_code=403, detail="无权访问此任务")
    # ...
```

#### 验证方式
1. 用户 A 上传图片获取 task_id。
2. 用户 B 用其 token 查询该 task_id，确认返回 403。

---

### Finding 5: 管理员推送缺少限制

**严重级别**: 🟠 MEDIUM  
**文件**: `routers/admin.py:816-861`  
**置信度**: 8/10

#### 问题描述
`POST /admin/api/v1/push` 允许 superadmin 发送推送通知。当前存在以下问题：
- 无 rate limit，可瞬间广播给所有用户
- 无 audit log，无法追溯谁发了什么
- `data: dict[str, str]` 字段未做 key 白名单，可注入任意 deep-link payload

#### 修复方案
1. **数据字段白名单**：
```python
class AdminPushRequest(BaseModel):
    title: str = Field(..., max_length=100)
    body: str = Field(..., max_length=500)
    user_id: int | None = None
    data: dict[str, str] | None = Field(None, description="只允许 screen, session_id")

    @model_validator(mode="after")
    def _check_data_keys(self):
        if self.data and not set(self.data.keys()).issubset({"screen", "session_id"}):
            raise ValueError("data 只允许包含 screen 和 session_id 键")
        return self
```

2. **增加审计日志**（记录到数据库或日志）：
```python
logger.info("admin_push sent_by=%s user_id=%s broadcast=%s title=%s", admin["sub"], body.user_id, body.user_id is None, body.title)
```

3. **广播推送增加二次确认**（可选）：要求显式 `confirm_broadcast=true` 参数。

#### 验证方式
1. 尝试发送含 `data: {"url": "https://evil.com"}` 的请求，确认返回 422。
2. 检查日志中包含推送发送记录。

---

## P2 — 低中危（2项）

### Finding 6: .env.example 含默认管理员弱密码

**严重级别**: 🟡 LOW-MEDIUM  
**文件**: `config.py:65-66`, `database.py:888-909`  
**置信度**: 8.5/10

#### 问题描述
`.env.example` 中：
```
ADMIN_DEFAULT_EMAIL=admin@example.com
ADMIN_DEFAULT_PASSWORD=changeme_now
```
开发者可能直接复制未修改。若数据库重置，`seed_default_admin()` 会自动重新创建该账号。

#### 修复方案
1. `.env.example` 中默认值留空或注释掉：
```
# 首次启动时自动创建默认管理员，生产环境必须修改
# ADMIN_DEFAULT_EMAIL=
# ADMIN_DEFAULT_PASSWORD=
```

2. `seed_default_admin()` 中增加弱密码检测：
```python
_COMMON_PASSWORDS = {"password", "123456", "changeme", "changeme_now", "admin"}
if password.lower() in _COMMON_PASSWORDS:
    logger.warning("Default admin password is weak. Change it immediately.")
```

#### 验证方式
1. 使用默认密码启动，确认日志输出弱密码警告。

---

### Finding 7: 用户自由文本字段未清理

**严重级别**: 🟡 LOW-MEDIUM  
**文件**: `routers/mobile.py`, `routers/webhook.py`  
**置信度**: 7.5/10

#### 问题描述
用户输入的自由文本字段（`allergen_list`, `disliked_ingredients`, `liked_flavors`, `destination_country`）直接存入 SQLite，后续在 WhatsApp 消息、API 响应、潜在的未来 admin web 界面中渲染时**未做 escape/sanitize**。

#### 修复方案
1. **Pydantic 层输入限制**：
```python
# models/schemas.py
class UserProfileUpdateRequest(BaseModel):
    target_language: str | None = Field(None, max_length=10)
    allergen_list: str | None = Field(None, max_length=200)
    # ...
```

2. **渲染层 escape**：WhatsApp 纯文本天然不支持 HTML/JS 执行，但 admin dashboard 若使用 web 技术，必须对所有用户内容做 HTML escape。

#### 验证方式
1. 设置 allergens 为 `<script>alert(1)</script>`，确认 WhatsApp 返回纯文本不执行脚本。
2. 未来 admin dashboard 实现时，确保模板自动 escape。

---

## 修复后验证清单

- [ ] `.venv/bin/pytest verify_bot.py -q` 全量通过
- [ ] 启动时不配置 `ADMIN_JWT_SECRET` → 应用拒绝启动
- [ ] 配置相同 `ADMIN_JWT_SECRET` 和 `JWT_SECRET` → 启动报错
- [ ] 使用 mobile token 调用 admin 端点 → 401
- [ ] SQL 注入测试 → 异常字段名返回 422，不执行 SQL
- [ ] 跨用户 task 查询 → 返回 403
- [ ] 恶意 data payload 推送 → 返回 422
- [ ] 弱密码启动 → 日志告警
