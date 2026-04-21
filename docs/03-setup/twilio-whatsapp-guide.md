# Twilio WhatsApp 接入零基础教程

目标：从「没听过 Twilio」到「手机用 WhatsApp 给 Bot 发消息并收到回复」。大约 **20-30 分钟**。

---

## 0. 你将得到什么

```
手机 WhatsApp
    ├─ 加入 Twilio 沙箱号（免费，共享号，仅测试用）
    └─ 发消息 → 自动路由到你本地电脑的 FastAPI → 调 Gemini → 回消息
```

Sandbox 限制：
- 号码是 Twilio 共享的 `+1 415 523 8886`，不是你独有
- 每个手机发起会话前必须先 `join <code>` 加沙箱
- 72 小时无交互会自动退出沙箱，要重新 `join`
- 仅自己手机能用（沙箱不对外）

**够不够用？** 开发/自用/给朋友演示完全够。要对公众开放再申请独立号（Meta 审核流程，见文末）。

---

## 1. 注册 Twilio 账号

1. 打开 [console.twilio.com](https://console.twilio.com/)
2. 右上角 **Sign up**，邮箱注册（国内邮箱可用，但推荐 Gmail 防触发风控）
3. 邮箱验证 → 手机号验证（可用国内手机号，+86 选 China）
4. 填写问卷时：
   - **What do you want to build**: Messaging
   - **What channel**: WhatsApp
   - **How do you want to build**: With code
   - **Language**: Python

注册后自动送 **$15 试用额度**，够你发几千条消息。

---

## 2. 找到 Account SID 和 Auth Token

这两个值是代码访问 Twilio 的凭据，相当于"用户名 + 密码"。

1. 登录 Console，首页中上部有 **"Account Info"** 卡片
2. 看到两个字段：

```
Account SID       ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx   （34 字符，以 AC 开头）
Auth Token        [View]   ← 点一下显示
```

3. 两个值都复制下来，稍后填到项目的 `.env` 里：

```bash
TWILIO_ACCOUNT_SID=AC你的实际值
TWILIO_AUTH_TOKEN=你的实际值
```

⚠️ **Auth Token 等同于密码**，永远不要提交到 Git。`.env` 已在 `.gitignore` 里。

---

## 3. 开启 WhatsApp Sandbox

1. 左侧导航 **Messaging** → **Try it out** → **Send a WhatsApp message**
2. **首次进入会弹"Activate Your Sandbox"同意书**
   - 内容：WhatsApp 服务由 Meta 子公司提供，Twilio 只是通道；你同意的是 Meta 的条款（个人开发者走 WhatsApp Business Solutions Terms 即可）
   - **直接勾选 → 点 Activate**。沙箱仅用于自己手机测试，不对外发消息，合规风险可忽略
3. 激活后页面最上方会显示：

```
Sandbox Number:       +1 415 523 8886
Sandbox Keyword:      join XXXX-YYYY     ← 两个英文单词，每个账号不一样
```

3. 用手机打开 WhatsApp，**给 `+1 415 523 8886` 发消息**，内容是 `join XXXX-YYYY`（换成你自己的 keyword）
4. 秒回："`Sandbox: You are all set! ...`"
5. 回到 Twilio 页面，下方会显示手机号已加入

✅ 此时你的手机已进入沙箱。

---

## 4. 安装 ngrok（让本地服务公网可达）

Twilio 需要一个 **HTTPS 公网 URL** 来回调你的代码。你本地跑的 `http://localhost:8000` Twilio 访问不到，所以用 ngrok 穿透一下。

```bash
# macOS
brew install ngrok/ngrok/ngrok

# 或者去 https://ngrok.com/download 下载

# 首次用需要注册 ngrok 账号（免费）拿 authtoken
ngrok config add-authtoken <你的 ngrok token>
```

---

## 5. 启动你的 Bot

先确保 `.env` 填好了：

```bash
GEMINI_API_KEY=你从 https://aistudio.google.com/apikey 拿到的 key
TWILIO_ACCOUNT_SID=AC...
TWILIO_AUTH_TOKEN=...
TWILIO_NUMBER=whatsapp:+14155238886    # 这就是沙箱号，固定值
REDIS_URL=redis://localhost:6379
DAILY_LIMIT=20
GEMINI_MODEL=gemini-3-flash-preview
VALIDATE_TWILIO_SIGNATURE=True
PUBLIC_BASE_URL=                       # 下一步 ngrok 跑起来后填
```

然后 Docker Compose 起服务（推荐）：

```bash
docker compose up --build
```

或者不用 Docker，需要自己起 Redis（`brew install redis && brew services start redis`），然后两个终端：

```bash
# 终端 A：API
uv run uvicorn main:app --host 0.0.0.0 --port 8000

# 终端 B：Worker
uv run arq worker.WorkerSettings
```

---

## 6. 启动 ngrok 拿公网 URL

新开一个终端：

```bash
ngrok http 8000
```

会看到类似输出：

```
Session Status     online
Forwarding         https://abc123-xyz.ngrok-free.app -> http://localhost:8000
```

复制那个 `https://abc123-xyz.ngrok-free.app`（每次重启 ngrok 会变）。

**同步两件事：**

1. 把它填回 `.env` 的 `PUBLIC_BASE_URL`：

```
PUBLIC_BASE_URL=https://abc123-xyz.ngrok-free.app
```

然后重启你的 API 服务（Docker 用 `docker compose restart api`）。
*为什么？* Twilio 签名是按"它发送时用的完整 URL"签的；本地服务看到的 `request.url` 是内网地址，必须告诉它真实公网 URL 才能验签通过。

2. 配到 Twilio：
   - 回到 Twilio Sandbox 页面
   - 找到 **"Sandbox Configuration"** 区域（或页面底部 **Sandbox Settings**）
   - **WHEN A MESSAGE COMES IN**: `https://abc123-xyz.ngrok-free.app/webhook`
   - **METHOD**: `HTTP POST`
   - 点 **Save**

---

## 7. 首次端到端验证

三条消息，依次用手机 WhatsApp 发给 `+1 415 523 8886`：

| 步骤 | 你发 | 应收到 |
|---|---|---|
| 1 | `hi` | `👋 欢迎使用 AI 旅行点餐助手...` |
| 2 | `allergy: peanut, shrimp` | `✅ 设置成功！ 已记住您的过敏原...` |
| 3 | 任意菜单照片 | 先：`🍽️ AI 营养师正在解析...`；10-15 秒后：含 `⚠️` 警告的完整报告 |

**如果第 3 步没收到第二条报告**：
- 看你的 `docker compose logs worker`，查是否有 `media download failed` 或 `gemini api error`
- 看 ngrok 页面（`http://127.0.0.1:4040`）确认 Twilio 有把请求送进来

---

## 8. 常见坑

### 8.1 `403 invalid signature`

- `PUBLIC_BASE_URL` 必须和 ngrok 输出的 URL **完全一致**（包含 `https://`、不带结尾斜杠）
- ngrok 重启后 URL 会变，要记得改 `.env` 并重启 API
- 临时绕过：`.env` 里设 `VALIDATE_TWILIO_SIGNATURE=False`（**仅开发环境**）

### 8.2 手机发 `join ...` 没反应

- WhatsApp 有时误判为垃圾消息，换个格式：`Join xxxx-yyyy`（首字母大写）
- 检查你确实用的是 Twilio 显示的 keyword（每个账号不同）

### 8.3 沙箱 72 小时失效

WhatsApp 限制：用户 72 小时没和 Bot 互动后，Bot 不能主动发消息，需用户再发一条来"刷新"会话。在 Sandbox 里表现为要重新 `join <code>`。生产号有 24 小时规则。

### 8.4 ngrok 免费版一小时限流

连接数 > 40/min 或流量过大时会 throttle。日常测试够用；自动化测试跑多了可能遇到。

### 8.5 国内网络访问 Gemini

`google-genai` SDK 默认走直连，国内需代理。你已有 SOCKS 代理环境变量（`ALL_PROXY`），本项目 Dockerfile 里继承即可；如果在 Docker 内调不通，在 `docker-compose.yml` 的 `api`/`worker` 服务加：

```yaml
environment:
  HTTPS_PROXY: http://host.docker.internal:7890    # 换成你的代理端口
  HTTP_PROXY: http://host.docker.internal:7890
```

---

## 9. 进阶：申请生产 WhatsApp 号

Sandbox 满足自用/演示；要对公众开放需要：

1. **Meta Business Account** — https://business.facebook.com/
2. **Twilio 申请 WhatsApp Sender** — Console → Messaging → Senders → WhatsApp senders
3. 提交公司/组织材料，Meta 审核 **2-7 天**
4. 选套餐：官方 WhatsApp Business 按消息计费（中国区价格约 $0.005/条 模板消息）

具体流程参考 Twilio 官方：[How to send a WhatsApp message with Twilio in production](https://www.twilio.com/docs/whatsapp/api)

---

## 10. .env 完整示例（Sandbox 场景）

```bash
# Gemini
GEMINI_API_KEY=AIzaSy...你的实际值
GEMINI_MODEL=gemini-3-flash-preview

# Twilio Sandbox
TWILIO_ACCOUNT_SID=AC你的实际值
TWILIO_AUTH_TOKEN=你的实际值
TWILIO_NUMBER=whatsapp:+14155238886

# 基础设施
REDIS_URL=redis://redis:6379           # Docker 内用服务名；裸机用 redis://localhost:6379
DAILY_LIMIT=20
LOG_LEVEL=INFO
DB_PATH=profiles.db

# 安全
VALIDATE_TWILIO_SIGNATURE=True
PUBLIC_BASE_URL=https://你的-ngrok-域名.ngrok-free.app
```

配完这份后 `docker compose up --build` → 手机发消息 → 通。
