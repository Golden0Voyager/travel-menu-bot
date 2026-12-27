# Security Policy / 安全政策

## Reporting a Vulnerability / 报告漏洞

如果你发现了安全漏洞（例如鉴权绕过、注入、敏感信息泄露或提示词注入导致的越权），请通过本仓库 GitHub 页面的 **Security → Advisories → Report a vulnerability**（Private vulnerability reporting）私下提交。

- 请勿在公开 Issue 或 Pull Request 中直接披露未修复的漏洞细节、攻击 PoC 或真实凭据。
- 请勿在 Issue 中粘贴真实的 API Key、Twilio Auth Token、JWT 密钥或 `.env` 内容。
- 我们会在收到报告后尽快核实并回复。

## Supported Versions / 支持范围

仅维护 `main` 分支的最新版本。自部署用户请及时跟进依赖安全更新（`uv.lock` 与 GitHub Dependabot 告警）。

## Secure Deployment Checklist / 自部署安全清单

- `VALIDATE_TWILIO_SIGNATURE=True`（生产环境必须开启 Twilio 签名校验）。
- `JWT_SECRET` 与 `ADMIN_JWT_SECRET` 使用独立的高强度随机值（可用 `openssl rand -hex 32` 生成），二者**不能相同**。
- `CORS_ORIGINS` 显式配置为你的前端域名，不要在生产环境使用通配符 `*`。
- `ADMIN_DEFAULT_PASSWORD` 留空时不会自动创建管理员；如使用种子超管初始化，请使用强密码并尽快修改。
- 数据库文件（`profiles.db*`）与 `.env` 已在 `.gitignore` 中忽略，请勿强制提交到 Git。
