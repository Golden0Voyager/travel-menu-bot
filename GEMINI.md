# Travel Menu Bot — 协作说明

本项目是开源的旅行菜单拍照翻译与过敏原研判助手（支持 WhatsApp 与 H5 网页端 `/app`，多视觉后端自动降级）。

- **环境约束**：包管理统一使用 `uv`（禁止 `pip`）；Python 版本要求 3.12+。
- **架构与命令**：详见 [README.md](README.md) 与 [CLAUDE.md](CLAUDE.md)，保持单一事实来源，不在本文件重复复制长文档。
- **质量门禁**：产品代码行覆盖与分支覆盖均为 100%（`fail_under = 100`），CI 必须通过 `ruff`、`mypy`、`uv audit` 与 `pytest --cov`。
- **隐私与凭据**：`.env`、API Key、Twilio Token 严禁提交；SQLite 数据库文件（`profiles.db*`）包含用户过敏史与手机号等本地数据，已在 `.gitignore` 忽略，严禁提交到仓库。
