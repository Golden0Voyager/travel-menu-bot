# Project Intelligence: Travel Menu Bot

集成在 WhatsApp 上的 AI 智能助手，专为国际旅行者提供菜单翻译、食材识别及过敏原预警。

## 🧠 AI 协作规范 (AI Patterns)
- **文档优先**: 所有重大功能变更、架构调整或进度更新必须同步至 `docs/` 目录。
- **协作模式**: 专注于多模态 AI (Gemini) 的 Prompt 策略优化与 WhatsApp Webhook 稳定性。
- **知识库索引**: 核心文档索引见 [Knowledge Base](./docs/KNOWLEDGE_BASE.md)。

## 📁 隔离规范 (Isolation)
- **凭据管理**: `.env`、Twilio/Meta API Keys 严禁提交。
- **数据隐私**: 用户上传的菜单照片及过敏史数据仅限本地缓存/加密存储，严禁提交至公共仓库。
- **环境隔离**: `docker-compose.yml` 中的卷挂载目录及日志文件 (`logs/`) 不被追踪。

---
*本文件确立为实验室协作规范，引导团队高效管理知识资产。*
