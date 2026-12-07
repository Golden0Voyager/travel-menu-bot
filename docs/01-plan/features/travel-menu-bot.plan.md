# PDCA Plan: travel-menu-bot

## Executive Summary
本项目是一个集成在 WhatsApp 上的 AI 智能助手，专为国际旅行者设计。用户通过发送菜单照片，机器人将自动识别菜名、翻译、解析食材组成，并根据用户的过敏史发出强警示。

## Context Anchor

| Dimension | Content |
|-----------|---------|
| WHY | 解决旅行者在异国文化中由于语言障碍导致的点餐难、误食过敏原的食品安全风险。 |
| WHO | 国际旅行者、在异国的长期居住者、有严重食物过敏史的人群。 |
| RISK | 1. OCR 识别错误：手写菜单或光线不足可能导致菜名误读；2. 过敏原漏报：AI 无法 100% 确定所有配料；3. 响应延迟：图片处理加多语言解析可能耗时较长。 |
| SUCCESS | 1. 成功识别图片菜单并返回翻译；2. 准确列出核心食材；3. 过敏原命中时实现“高亮/大图/警示符号”通知。 |
| SCOPE | In-scope: WhatsApp Webhook 集成、多模态 AI (Gemini) 菜单解析、过敏原知识库、多语言翻译。 Out-of-scope: 支付功能、在线预订、非 WhatsApp 平台的直接集成。 |

## 1. Requirements

### Must have
- **WhatsApp 集成**: 基于 Meta WhatsApp Cloud API 的消息收发流。
- **多模态识别 (Vision)**: 拍照上传后的 OCR 识别及图像内容理解。
- **过敏原警示系统**: 允许用户预设过敏原，识别到相关食材时触发显著警示。
- **核心成分解析**: 列出菜肴涉及的主要食材。

### Should have
- **多语言切换**: 用户可选择目标翻译语言。
- **文化背景介绍**: 对特色菜肴提供简短的文化或历史背景介绍（如“为什么这道菜在托斯卡纳很有名”）。

### Could have
- **用户档案**: 记忆用户的过敏史，无需重复输入。
- **离线指南**: 生成一个 PDF 或文本摘要，方便在无信号处参考。

## 2. Architecture Preview
1. **Frontend**: WhatsApp 客户端。
2. **Backend**: Python (FastAPI) 部署在云端。
3. **Core Engine**:
   - **Gateway**: WhatsApp Cloud API / Twilio。
   - **Brain**: Gemini 1.5 Pro (擅长处理长文本菜单和精准食材识别)。
   - **Storage**: Redis/SQLite (存储用户会话状态和过敏偏好)。

## 3. Task Breakdown
1. [Plan] 完成 travel-menu-bot 方案深化与设计（当前步骤）。
2. [Design] 详细设计 API 交互流与 Prompt 策略。
3. [Do] 集成 WhatsApp Webhook。
4. [Do] 开发 AI 菜单解析与过敏原逻辑模块。
5. [Check] 针对真实菜单图进行模拟测试。
6. [Report] 项目总结与部署指南。
