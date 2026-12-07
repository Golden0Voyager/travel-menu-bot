# ModelScope 识图模型横评（2026-12-07）

目的：在本地无法直连 Gemini 的情况下，从用户提供的 ModelScope 候选中挑出「识别 + 过敏原
输出」综合最优的模型，用于本地真实链路调试，并为后续是否替换默认后端提供依据。

## 方法

- 样本：`scripts/eval_samples/` 下 4 张自生成合成菜单（非真实用户照片），共 8 道菜，
  泰文 + 英文 + 价格，覆盖炒粉、船面、南部咖喱、青木瓜沙拉、冬阴功、炒河粉、清迈咖喱面、绿咖喱。
- 调用路径：与线上完全一致，`ai_engine.analyze_menu_with_allergens` → ModelScope OpenAI 兼容端点
  `https://api-inference.modelscope.cn/v1/chat/completions`，提示词、JSON Schema、图片压缩（1024px）
  均相同；`allergens="Peanut, Shellfish"`，`target_lang="zh"`。
- 评分：`scripts/eval_menu_vision.py` 的 `score_report`。菜名对齐已支持双语（英文名后附泰文/中文译名
  不再误判）；过敏原按期望集合计算召回；隐藏过敏原漏报单独标记。
- 每个模型每张样本跑 1 次；时延只计成功那次请求。ModelScope 免费端点会返回
  `Throttling.ServiceOverloaded`（HTTP 429，服务过载而非账号额度），脚本按 20/40/60s 退避重试。

## 可用性核对

| 用户给的 ID | 实际结果 | 本次使用 ID |
|---|---|---|
| `XingChen-AGI/Xing4.1-Preview` | HTTP 403，当前账号无模型访问权限 | 不可用，未计入 |
| `MiniMax/MiniMax-M3.1-Flash` | 可用（不在 `/v1/models` 列表内） | 原 ID |
| `ZhipuAI/GLM-5.3-Flash` | 可用（不在 `/v1/models` 列表内） | 原 ID |
| `Qwen/Qwen4-35B-A3B` | 可用 | 原 ID |
| `deepseek-ai/DeepSeek-V4.1-Flash` | 报 `has no provider supported` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` |
| `Qwen/Qwen3.5-397B-A17B` | 可用 | 原 ID |

附带发现：列表里的 `MiniMax/MiniMax-M3`、`ZhipuAI/GLM-5.2` 反而是旧型号——前者无 provider，
后者明确只支持文本、拒绝图片输入。不要按列表名想当然选型。

## 总表（4 样本 / 8 道菜）

| 模型 | 解析成功 | 菜名识别 | 过敏原召回 | 隐藏项漏报样本 | 平均耗时 |
|---|---|---|---|---|---|
| `Qwen/Qwen4-35B-A3B` | 4/4 | 1.00 | 0.817 | 2/4 | **8.9s** |
| `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 4/4 | 1.00 | 0.858 | 2/4 | 10.2s |
| `MiniMax/MiniMax-M3.1-Flash` | 4/4 | 1.00 | 0.858 | 2/4 | 33.4s |
| `Qwen/Qwen3.5-397B-A17B` | 4/4 | 1.00 | **0.917** | **1/4** | 51.7s |
| `ZhipuAI/GLM-5.3-Flash` | 4/4 | 1.00 | 0.867 | 2/4 | 84.5s |

所有模型菜名识别与结构化解析都是 100%，差异集中在**隐性过敏原**和**时延**。

## 分样本：过敏原召回

| 样本 | Qwen4-35B | DeepSeek-1017 | MiniMax-M3.1 | Qwen3.5-397B | GLM-5.3 |
|---|---|---|---|---|---|
| bangkok-noodles（炒宽粉/船面） | 0.67 | 0.83 | 0.83 | 0.67 | 0.67 |
| southern-curry（南部咖喱/青木瓜） | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| phuket-seafood（冬阴功/炒河粉） | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| chiang-mai-kitchen（清迈面/绿咖喱） | 0.60 | 0.60 | 0.60 | **1.00** | 0.80 |

最难的同样是两道「汤底/酱料藏过敏原」的菜：

- **船面 Boat Noodles**：多数模型只报 `Fish/Soy`，漏掉虾酱带来的 `Shellfish`。只有 GLM-5.3、
  DeepSeek-1017、MiniMax-M3.1 报了 Shellfish。
- **清迈咖喱面 Khao Soi**：需要同时推断蛋面（Egg）、花生碎（Peanut）、鱼露（Fish）。
  只有 Qwen3.5-397B 全中；GLM 漏花生；其余漏 Egg+Peanut 或 Fish+Peanut。

## 输出质量观察

- 翻译：397B 的「泰北咖喱面（金面）」、Qwen4 的「泰式豉油炒宽河粉」、DeepSeek 的「泰北咖喱鸡蛋面」
  都自然；MiniMax 会给「船面（泰式猪血面）」这类补充说明，信息更足但更长。
- 安全等级：各家都能给出 `safe/caution`，但同一道菜分歧明显（例如 Pad See Ew 有 safe 也有
  caution）。这说明 safety 判定更多受提示词阈值影响，不宜拿本次单轮结果当模型优劣证据。
- 时延波动大：GLM-5.3 单张 68–107s，397B 27–68s，免费端点偶尔 429；Qwen4/DeepSeek 基本 5–18s。

## 结论与推荐

1. **质量优先（推荐作为 ModelScope 默认）：`Qwen/Qwen3.5-397B-A17B`**
   唯一把 Khao Soi 隐藏项全部识别出来的模型，过敏原召回最高、隐藏项漏报最少。
   代价是 50s 左右的等待，只适合调试或「准确性 > 速度」的场景。
2. **速度优先：`Qwen/Qwen4-35B-A3B`**
   8.9s 最快、解析稳定，但船面和清迈面的隐性过敏原漏得最多。不建议作为过敏原场景的唯一判断依据。
3. **均衡备选：`deepseek-ai/DeepSeek-V4.1-Flash-1017`**
   10s 左右、召回 0.858，船面能报出 Shellfish；比 Qwen4 略稳，适合想在本地快速多跑几轮时使用。
4. **不建议**：`MiniMax/MiniMax-M3.1-Flash`（33s 且无额外收益）、`ZhipuAI/GLM-5.3-Flash`
   （85s、波动大，质量没换来速度）。

上线默认仍保持 Gemini；ModelScope 只作本地调试后端。若未来考虑切换，建议先用**真实菜单照片**
把 Qwen3.5-397B 与 Gemini 做同图对比，重点看船面、咖喱、凉拌类隐性过敏原，再决定是否调整默认值。

## 复现

```bash
# 合成样本（已入库）
uv run python scripts/eval_menu_vision.py --make-samples

# 单模型对比（脚本在临时目录，按需重建；核心是直接调 analyze_menu_with_allergens）
MODELSCOPE_API_KEY=... VISION_PROVIDER=modelscope \
  uv run python compare_models.py "Qwen/Qwen3.5-397B-A17B" out.json
```

样本仅 4 张、每模型单轮，结论用于方向筛选，不作为统计显著的生产证据。
