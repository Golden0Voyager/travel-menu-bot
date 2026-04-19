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

1. 复制 `.env.example` 为 `.env`，填入 Twilio + Gemini 凭据
2. `docker compose up --build`
3. 按 [docs/03-setup/twilio-whatsapp-guide.md](docs/03-setup/twilio-whatsapp-guide.md) 配置 Twilio Webhook

## 文档

- [设计文档](docs/02-design/features/travel-menu-bot.design.md)
- [Twilio WhatsApp 接入教程](docs/03-setup/twilio-whatsapp-guide.md)
