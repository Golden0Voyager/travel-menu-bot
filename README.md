# travel-menu-bot

基于 WhatsApp + Gemini 3 的旅行菜单翻译与过敏原研判机器人。
用户拍下外文菜单，Bot 在 10-15 秒内返回结构化翻译 + ⚠️ 过敏原警告。

## 功能

- **菜单 OCR + 翻译**：Gemini 3 Flash Preview 一步完成识别、翻译、食材推断
- **隐性食材预警**：主动推断"咖喱里的虾酱"、"甜点里的奶制品"
- **过敏原个性化**：每用户一份档案，`allergy: peanut, shrimp` 即设
- **每日限额**：20 次/用户，防免费 API 被刷

## 技术栈

- FastAPI + arq (Redis 任务队列)
- `google-genai` 新 SDK（async）
- Twilio WhatsApp Sandbox
- SQLite (WAL) 存档
- Docker Compose 一键启动

## 本地启动

### 方式 A：Docker 一键启动（推荐）
1. 复制 `.env.example` 为 `.env`，填入 Twilio + Gemini 凭据
2. `docker compose up --build`
3. 按 [docs/03-setup/twilio-whatsapp-guide.md](docs/03-setup/twilio-whatsapp-guide.md) 配置 Twilio Webhook

### 方式 B：本地分步启动（开发调试）
需先确保本地 Redis 已启动 (`brew services start redis`)，然后在三个独立终端运行：
```bash
# 1. 启动 API 服务
uv run uvicorn main:app --host 0.0.0.0 --port 8000

# 2. 启动异步任务 Worker
uv run arq worker.WorkerSettings

# 3. 启动公网穿透 (需将显示的 URL 配置到 Twilio Webhook)
ngrok http 8000
```

# 运行与维护指南

## 核心启动命令
见上文“本地启动”章节。

## 高级配置优化 (Mac 开发者推荐)

为了获得最佳性能，建议在 **Docker Desktop Settings** 中进行以下设置：
- **General**: 选择 `VirtioFS` 作为文件共享实现（提升 I/O 速度）。
- **Resources**: 分配至少 `2 CPUs` 和 `4 GB Memory`；`Disk limit` 建议设为 `64GB`。
- **Virtual Machine**: 开启 `Apple Virtualization framework` 并勾选 `Use Rosetta`。
- **Beta features**: 开启 `Enable the Logs tab` 以获得全景日志视图。

## 代理设置 (针对国内环境 + Clash Verge)

若您使用 Clash Verge 且需要容器访问外网（如 Gemini API）：
1. **Clash 设置**: 必须开启 **「局域网连接 (Allow LAN)」**。
2. **确认端口**: 确认 Clash 的 HTTP 端口（通常为 `7890` 或 `7897`）。
3. **Docker 代理**: 在 Docker 的 `Resources -> Proxies` 中：
   - 模式选 `Manual configuration`。
   - 填入 `http://host.docker.internal:7897`（端口需与 Clash 一致）。
   - Bypass 填入 `localhost,127.0.0.1,host.docker.internal,redis`。

## 日志与调试

- **实时日志**: `docker compose logs -f`
- **ngrok 监控**: 在浏览器访问 `http://127.0.0.1:4040` 即可查看所有 incoming Webhook 请求的详细 Payload 和响应。
- **确认 ngrok 状态**: 运行 `pgrep -fl ngrok`。

## 开发者与维护者

- **Developer**: Haining Yu
- **Last Updated**: 2026-04-21

### 今日更新摘要 (2026-04-21)
1. **Docker 深度优化**: 配置了 VirtioFS、M芯片虚拟化及全景日志监控。
2. **网络代理适配**: 彻底打通了容器在关闭 TUN 模式下通过 7897 端口访问 Gemini API 的通道。
3. **稳定性修复**: 
   - 修复了 Dockerfile 遗漏数据目录导致知识库失效的问题。
   - 增加了 **长消息自动切分逻辑**，解决了长菜单报告触发的 Twilio 1600 字符限制报错（HTTP 400）。
   - 优化了 System Prompt 确保 AI 输出更符合 WhatsApp 交互习惯。

---
*bkit Vibecoding Kit v2.0.4 - Gemini CLI Native Edition*
