# 识图模型评测与选型决策（Task B，2026-12-07）

## 结论

**不更换默认模型，不调整默认压缩尺寸（1024px）。** 本次交付评测 harness 与离线可复现的失败样本；
live 对比未能在本机网络环境完成（原因见下），在没有「候选过敏原召回不劣于基线」的证据前，
按 brief 决策规则不改 `config.py` 的 `gemini_model` 默认值。

## 候选核实（Google 官方文档，2026-12-07 抓取）

来源：https://ai.google.dev/gemini-api/docs/models

| 候选 | 官方页标注 | Endpoint |
|---|---|---|
| `gemini-3-flash-preview`（现基线） | Preview | `gemini-3-flash-preview` |
| `gemini-3.8-flash` | Stable | `gemini-3.8-flash` |
| `gemini-4-hydrogen` | Gemini 4（面向日常效率任务） | `gemini-4-hydrogen` |

备选稳定版 Flash：`gemini-3.6-flash`。2.5 系列官方页已标注 deprecated，不纳入候选。

## 评测设施（已落地）

- `scripts/eval_menu_vision.py`：默认 mock 干跑；`--live` 需显式传候选模型（≤3）、样本 ≤30、
  且环境中存在 `GEMINI_API_KEY`（脚本不读取 `.env` 文件）。评分维度含菜名识别、过敏原召回、
  隐藏过敏原漏报严重失败标记、解析成功率、时延。
- 合成样本 2 张（自生成泰文/英文菜单图，`scripts/eval_samples/`，用 Ayuthaya 泰文字体渲染）：
  Bangkok Noodles（Pad See Ew、Boat Noodles）、Southern Curry（Gaeng Tai Pla、Som Tum）。
- `ai_engine` 新增仅供评测对比的 `model=` / `max_dim=` 参数（缺省行为与改动前一致，
  既有 monkeypatch 调用方式不受影响），`_compress_image(max_dim=...)` 可对比 1024/1536/2048。

## Mock 红证明（基线失败样本可复现）

mock 分析器只报每道菜首个过敏原，harness 结果：

- parse_rate 1.0，name_recall 1.0，**allergen_recall 0.367，hidden_miss_count 2/2**
  （漏报鱼露 Fish、虾酱类 Shellfish 等隐藏过敏原，按规则记严重失败）

这证明 harness 能在离线环境检出隐藏过敏原漏报；真实模型的质量对比必须等 live 跑通后补测。

## Live 尝试记录（未完成，如实登记）

- 尝试：基线模型 `gemini-3-flash-preview`、1024px、2 张样本，期望在免费额度内完成。
- 结果：请求未完成。诊断：`curl https://generativelanguage.googleapis.com/v1beta/models`
  20 秒超时（http 000，connect 0.000s），且当前 shell 环境无 `HTTPS_PROXY` 等代理配置，
  TCP 直连不可达。进程挂起数分钟后被主动终止，**无已完成请求、无费用产生**。
- 处置：按 brief「无 Key 时」分支交付（Key 在环境中存在，但网络条件不满足 live）；
  默认模型与 1024px 尺寸保持不变。待网络/代理可用时，直接运行：
  `uv run python scripts/eval_menu_vision.py --live --models gemini-3-flash-preview,gemini-3.8-flash,gemini-4-hydrogen --max-dim 1024`
  再以同一 harness 对比 1536px，满足「召回不劣 + 综合胜出」才改默认配置。

## ModelScope Qwen 实测补充（2026-12-07，本地真实后端）

应本地实测需要新增可选后端（`VISION_PROVIDER=modelscope`，默认仍为 Gemini）：
OpenAI 兼容端点 `https://api-inference.modelscope.cn/v1/chat/completions`，模型
`Qwen/Qwen4-35B-A3B`。先行探针确认该模型支持图片输入（image_tokens 1352）且
能正确识别合成菜单的菜名与价格（1.6s）。

端到端（本地 uvicorn + 游客登录 + 上传合成菜单）结果：

| 样本 | 识别 | 过敏原召回 | 耗时（含轮询） |
|---|---|---|---|
| Bangkok Noodles | Pad See Ew、Boat Noodles 全对 | 5/6（船面漏 Shellfish） | 约 30s |
| Southern Curry | แกงไตปลา（南泰咖喱）、ส้มตำ 全对 | 5/5 | 约 22s |

合计过敏原召回 **10/11**。耗时主要来自推理模型的思考开销与前端 1.2–2s 轮询间隔；
免费端点偶发限流（429），客户端已带一次重试。结论：可用于本地真实链路验证，
但正式替换 Gemini 前仍需用真实菜单照片再测一轮过敏原召回（尤其船面这类
汤底含虾酱的隐性项）。

## 预处理与提示词

- 尺寸：保留服务端最长边 1024（既有单测钉住该行为）；H5 前端先行压缩到 1600 再由服务端二次压缩，
  在 live 补测前不调整，并已通过 `max_dim` 参数把对比能力留给后续评测。
- 提示词：不改 `MenuReport`/`Dish` 契约。泰国菜知识注入沿用既有 grounding 机制
  （`knowledge_base.find_matching_dishes` → `build_grounding_context`），本次 Task A 扩容数据后
  注入覆盖显著扩大；泰文无空格子串匹配缺口已在 `knowledge_base` 最小修复并加测。
