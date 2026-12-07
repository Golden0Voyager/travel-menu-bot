# UX & Architecture Design: travel-menu-bot

## 1. Product Vision & Anchor (产品定位)

| Dimension | Content |
|-----------|---------|
| **WHY (核心痛点)** | 解决旅行者在异国面临的**双重焦虑**：语言不通带来的点餐盲区，以及误食过敏原带来的致命安全隐患。 |
| **WHO (目标受众)** | 1. 跨国旅行者； 2. 数字游民/异国暂居者； 3. **核心高净值用户**：有严格饮食禁忌（如麸质、坚果、海鲜过敏）及素食主义人群。 |
| **RISK (业务风险)** | 1. **UX 阻断**：AI 多模态推理耗时过长导致体验折损甚至接口超时；2. **推断幻觉**：漏报致命过敏原引发的安全事故；3. **排版限制**：WhatsApp 消息气泡内的格式展现。 |
| **SUCCESS (成功指标)** | 1. **核心转化**：用户成功通过 Bot 完成点餐并规避过敏原；2. **留存**：旅行期间的持续复用率。结果不仅是“翻译”，更是**“标注与决策建议”**。 |
| **SCOPE (首期范畴)** | WhatsApp 接入、对话式过敏原配置 (Onboarding)、基于 Gemini 3 Pro 的图像语义翻译与隐性食材溯源。 |

## 2. User Journey (用户体验路径)

作为基于 WhatsApp 的轻量级服务，体验必须即用即走（Zero Friction）：
1. **冷启动 (Onboarding)**：用户首次发消息（或主动输入如 "Allergy: nuts"），系统自动识别意图，将其过敏倾向存档并用 WhatsApp 格式确认配置成功。
2. **使用期 (Usage)**：用户拍下满是外文的纸质菜单发给 Bot。Bot 瞬间回复“正在运用 AI 研判，请耐心等待 10 秒...”（缓解等待焦虑），随后返回包含 ⚠️ 预警和翻译的结构化报告。
3. **风控期 (Safety Guard)**：隐性食材（如咖喱中的暗藏虾酱）必须被重点标记以引发用户警觉。

## 3. Architecture Options (架构选型规划)

### Option A — 简单图像透传 (Minimal Relay)
- 此方案仅做图像透传翻译。无法记录过敏史，失去核心“排雷”价值。**舍弃**。

### Option B — 重度微服务体系 (Complex Microservices)
- 拆分 OCR、翻译、食材库对比。优点是可解释性强。缺点是 Time-to-market（上线周期）长，且级联延迟极高，破坏实时点餐体验。**舍弃**。

### Option C — AI 单体推理网关 (Pragmatic AI Hub - **Selected**)
- **定位**：依托 FastAPI 作为高性能 I/O 节点，Gemini 3 Pro 作为统一的大脑（One-pass inference），辅以本地 SQLite 做极轻量状态与偏好记录。
- **商业考量**：用极低的开发维护成本（TCO）直接实现高阶逻辑，充分压榨大模型多模态能力。

## 4. Technical Stack (技术栈说明)
- **AI Model**: Gemini 3 Pro (Vision/Reasoning)
- **Framework**: FastAPI (Python 3.12+)
- **Package Manager**: `uv` (严格依据工作区规范，保证环境一致性与极速依赖解析)
- **Integration**: Twilio WhatsApp API
- **Storage**: SQLite
- **Deployment**: Dockerized, 适配轻量云服务。

## 5. System Sequence & Async Webhook (系统时序与防超时设计)

🤖 针对核心风险：**Twilio Webhook 15秒硬性超时机制**，系统必须采用**异步分离**设计：

1. **Webhook In**: WhatsApp 接收图片及 Message ID 并推至 FastAPI。
2. **Intent Routing**: 路由层判断是「文本指令（修改过敏原）」还是「图片分析」。
3. **Fast Acknowledgment & Async Fallback**: 若为图片，FastAPI **立即**触发 Background Task，并向 Twilio 返回 200 OK（同时发送提示语 `"🍽️ AI 营养师正在解析菜单并筛查过敏原，约需 10 秒..."`）。
4. **Data Privacy (内存流转)**：FastAPI 下载 Twilio 传来的原图，**仅在内存中短暂停留并转为 bytes**，绝不落盘持久化。
5. **AI Reasoning**: 结合 SQLite 查出的过敏配置，请求 Gemini 3。
6. **Webhook Out**: Gemini 分析完成后，调用 Twilio API (`POST /Messages`) 通过异步回调将研判报告发至用户。

## 6. Prompt Engineering (AI 提示词与交互防坑)

针对 WhatsApp 的富文本限制（不支持 `#` 标题等传统 Markdown），Prompt 必须特殊定制：

```text
Role: Professional Chef & Clinical Dietitian.
Task: 
1. Transcribe the menu in the image.
2. Translate items to the user's preferred language.
3. INFER hidden ingredients (e.g., hidden oils, fish sauces, dairy in curries).
4. CROSS-CHECK against user's specific allergens: {allergens}.
5. Explicitly output a safe/unsafe determination.

CRITICAL FORMATTING GUIDELINES for WhatsApp:
- DO NOT use markdown headers (# or ##).
- Use `*text*` for bold emphasis (e.g., *⚠️ ALLERGY WARNING*).
- Use `_text_` for italicized descriptions.
- Use `~text~` for strikethrough if you want to eliminate an option.
- Highlight offending ingredients clearly so the user can show it to the waiter.
```

## 7. Data Schema & Cost Control (数据底座与风控)

引入 `state` 来管理上下文，引入 `daily_usage_count` 以防由于免费 API 引发恶意刷单导致的成本失控：

```sql
CREATE TABLE user_profiles (
    whatsapp_id TEXT PRIMARY KEY,
    target_language TEXT DEFAULT 'zh',
    allergen_list TEXT,                     -- 逗号分隔的过敏原 (如："Peanut, Gluten")
    state TEXT DEFAULT 'idle',              -- 会话状态 (idle, waiting_setup 等)
    daily_usage_count INTEGER DEFAULT 0,    -- 每日用量 (用于成本预警/控制)
    last_interaction TIMESTAMP
);
```

## 8. Ref Links
- **核心逻辑参考**: [Reczipes3](https://github.com/nondescript74/Reczipes3)
- **WhatsApp Bot 参考**: [SentinelEye](https://github.com/R-Roy03/SentinelEye_bot_prototype)
