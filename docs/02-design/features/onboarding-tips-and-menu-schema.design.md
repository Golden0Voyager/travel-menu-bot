# Design: Onboarding Tips & Menu Schema 升级

> 日期：2026-05-14
> 状态：Draft（待 review）
> 关联讨论：用户提出（a）拍摄局部/不全痛点、（b）译文丢失原编号锚点、（c）emoji 信息密度不足、（d）想看菜品背景知识

## 0. 概览

本次改动捆绑解决 4 个用户体验问题：

| # | 痛点 | 改动 |
|---|---|---|
| A | 新用户首次拍菜单常常拍局部 / 拍不全 | 首次任意消息触发 onboarding + 详尽拍摄 tips；老用户偶发简短提醒 |
| B | 译文丢失原菜单编号与原文菜名，对位困难 | 菜单输出全面 schema 化（Pydantic + Gemini `response_schema`），保留原始编号 + 原文菜名 + 译文三栏 |
| C | ✅/⚠️ 二元 emoji 信息密度低，饮食属性单 emoji 表达不清 | 主标三档 ✅/⚠️/❌ + 副标英文全词标签 `[Vegan][Halal][GF]` + 过敏原 / 辣度 / 推荐 emoji |
| D | 用户对某道菜想深入了解（食材、历史、地理、文化、旅客小贴士） | 新命令 `tell N`，按菜引用 menu_context 中的菜品调用 Gemini 生成全维度背景 |

三个改动共享同一架构升级：**schema 化输出 + menu_context 从 `list[str]` 升级为 `list[dict]`**，因此最适合在同一 PR 里一次完成。

---

## 1. 改动 A：新用户拍摄 tips & onboarding

### 1.1 触发逻辑

`main.py:whatsapp_webhook` 在已有 `profile = get_user_profile(whatsapp_id)` 之后，根据 `profile is None` 区分新老用户：

- **新用户首发图片**：
  - 同步 TwiML 返回既有 `analyzing` ACK（剩余次数信息保留）
  - BackgroundTasks 内**先**发 `welcome_new + photo_tips_full` 一条消息，**再**调 `analyze_and_reply`
  - 用户感知：① 即时 ACK → ② 1-2 秒后 onboarding+tips 到达 → ③ 10-15 秒后解析结果

- **新用户首发文本**：
  - 现有 `welcome_new + guide + help_hint` 之后追加 `photo_tips_full`，一条消息内给齐

- **老用户文本 onboarding**：
  - 现有 `welcome_back + guide + help_hint` 之后追加 `photo_tips_short`

- **老用户图片**：保持现状（ACK + 解析结果，不加 tips，避免每次发图都被啰嗦）

### 1.2 新 i18n key

| key | 用途 | 英文样本长度 |
|---|---|---|
| `photo_tips_full` | 首次详尽 6 条 | ~280 字符 |
| `photo_tips_short` | 老用户简短 1 行 | ~50 字符 |

具体 30 语言翻译见**附录 A**。

### 1.3 影响文件

- `main.py`：onboarding 分支增加新/老用户区分；新用户图片路径在 BackgroundTasks 里多发一条 onboarding 消息
- `i18n.py`：新增 2 个 key × 30 语言
- `verify_bot.py`：3 个新测试

---

## 2. 改动 B：菜单输出 schema 化

### 2.1 Pydantic 数据模型

在 `ai_engine.py` 中定义（也可拆出独立 `schemas.py`，初版先放 ai_engine.py）：

```python
from enum import Enum
from pydantic import BaseModel, Field

class DishSafety(str, Enum):
    SAFE = "safe"        # 渲染为 ✅
    CAUTION = "caution"  # 渲染为 ⚠️ 可能含
    UNSAFE = "unsafe"    # 渲染为 ❌ 确认含

class DishAttribute(str, Enum):
    VEGAN = "Vegan"
    VEGETARIAN = "Vegetarian"
    HALAL = "Halal"
    KOSHER = "Kosher"
    GLUTEN_FREE = "GF"
    DAIRY_FREE = "DF"
    NUT_FREE = "NF"

class Dish(BaseModel):
    seq: int = Field(description="List sequence starting from 1")
    original_number: str | None = Field(default=None, description="Number printed on the menu, e.g. '5' or 'A12'")
    original_name: str = Field(description="Dish name in original language, always preserved")
    translated_name: str = Field(description="Translated dish name in target language")
    safety: DishSafety
    safety_reason: str | None = Field(default=None, description="If caution/unsafe, the offending ingredient")
    attributes: list[DishAttribute] = Field(default_factory=list)
    allergen_emojis: str = Field(default="", description="Concatenated emojis: 🥜🦐🥛🌾🐟🥚🦀")
    spice_level: int = Field(default=0, ge=0, le=3, description="0 none, 1-3 mild/medium/hot")
    price_original: str | None = Field(default=None, description="e.g. '50K IDR'")
    price_converted: str | None = Field(default=None, description="e.g. '23 CNY'")
    is_top_pick: bool = False

class TopPickReason(BaseModel):
    seq: int
    reason: str

class MenuReport(BaseModel):
    risk_summary: str = Field(description="One-line risk overview for the user's allergens")
    dishes: list[Dish]
    top3_reasons: list[TopPickReason] = Field(default_factory=list)
    cultural_note: str | None = Field(default=None, description="Optional one-line cultural context for the whole menu")
```

### 2.2 Gemini 调用改造

`ai_engine.analyze_menu_with_allergens` 改造要点：

- 返回类型从 `str` → `MenuReport | str`（错误路径保留 `str` 直接转发）
- 调用配置：

```python
response = await _client.aio.models.generate_content(
    model=settings.gemini_model,
    contents=["请分析这份菜单图片。", types.Part.from_bytes(...)],
    config=types.GenerateContentConfig(
        system_instruction=_build_system_prompt(...),
        response_mime_type="application/json",
        response_schema=MenuReport,
        temperature=0.3,
    ),
)
report = MenuReport.model_validate_json(response.text)
```

- system prompt 简化：删除"WhatsApp Formatting Rules"段（格式由 renderer 负责），保留：角色、grounding、过敏原列表、价格汇率、TOP 3 推荐规则、"top 10 dishes if too large"
- prompt 显式列出每个 Dish 字段语义 + 给 few-shot 示例

### 2.3 Renderer 模块

新建 `renderer.py`：

```python
from i18n import t
from ai_engine import MenuReport, Dish, DishSafety

_SAFETY_ICON = {
    DishSafety.SAFE: "✅",
    DishSafety.CAUTION: "⚠️",
    DishSafety.UNSAFE: "❌",
}

def render_menu_report(report: MenuReport, lang: str) -> str:
    lines: list[str] = []
    lines.append(f"*⚠️ {t('risk_summary_label', lang)}*")
    lines.append(report.risk_summary)
    lines.append("")
    for dish in report.dishes:
        lines.append(_render_dish_line(dish))
        if dish.price_original:
            price = dish.price_original
            if dish.price_converted:
                price = f"{price} (≈ {dish.price_converted})"
            lines.append(f"   _{price}_")
    if report.top3_reasons:
        lines.append("")
        lines.append(f"*🏆 {t('top3_label', lang)}*")
        dish_by_seq = {d.seq: d for d in report.dishes}
        for r in report.top3_reasons:
            d = dish_by_seq.get(r.seq)
            if d:
                lines.append(f"{r.seq}. {d.translated_name} — {r.reason}")
    if report.cultural_note:
        lines.append("")
        lines.append(f"_{report.cultural_note}_")
    lines.append("")
    lines.append(t("dish_list_legend", lang))
    lines.append(t("disclaimer", lang))
    return "\n".join(lines)

def _render_dish_line(dish: Dish) -> str:
    parts = [f"{dish.seq}.", _SAFETY_ICON[dish.safety]]
    if dish.original_number:
        parts.append(f"*#{dish.original_number}*")
    parts.append(f"*{dish.original_name}*")
    parts.append(f"/ {dish.translated_name}")
    if dish.safety_reason:
        parts.append(f"— {dish.safety_reason}")
    if dish.attributes:
        parts.append(" ".join(f"[{a.value}]" for a in dish.attributes))
    if dish.allergen_emojis:
        parts.append(dish.allergen_emojis)
    if dish.spice_level > 0:
        parts.append("🌶️" * dish.spice_level)
    if dish.is_top_pick:
        parts.append("🌟")
    return " ".join(parts)
```

> 注：`risk_summary_label` 和 `top3_label` 是已有 / 新增的小 i18n key，沿用 i18n.py 既有命名风格。

### 2.4 输出样例

用户看到的最终 WhatsApp 消息（中文 UI 用户视角）：

```
*⚠️ 风险总览*
今日检测到 2 道含花生、1 道含虾的菜品。

1. ✅ *#5* *Gado-Gado* / 印尼蔬菜沙拉 [Vegan] [GF] 🥜 🌟
   _50K IDR (≈ 23 CNY)_
2. ❌ *#7* *Sate Babi* / 猪肉沙嗲 — 含花生酱 [DF] 🥜🥜
   _45K IDR (≈ 21 CNY)_
3. ⚠️ *Ikan Bakar* / 烤鱼 — 可能含虾酱 [Halal] [GF] 🌶️🌶️
   _80K IDR (≈ 37 CNY)_

*🏆 TOP 3 推荐*
1. Gado-Gado — 唯一对花生过敏者也安全的素食选项
2. Nasi Putih — 中性配菜，零风险
3. Es Teh Manis — 解辣首选

_这是椰风海韵的标准印尼套餐组合_

_💡 #N = 菜单原编号 · 发送 `order 1,3` 引用上方列表序号 · 发送 `tell 1` 了解菜品背景_
_本结果由 AI 推断，仅供参考_
```

### 2.5 menu_service 改造

`analyze_and_reply` 改为：

```python
report = await analyze_menu_with_allergens(...)  # MenuReport | str
if isinstance(report, str):
    # 错误路径，直接发用户
    await send_whatsapp(twilio, whatsapp_id, report)
    return
text = renderer.render_menu_report(report, target_lang)
text += t("disclaimer", target_lang)
await send_whatsapp(twilio, whatsapp_id, text)

# 升级后的 menu_context 存 dict 列表
if on_dishes_extracted:
    dishes_for_context = [
        {
            "seq": d.seq,
            "original_number": d.original_number,
            "original_name": d.original_name,
            "translated_name": d.translated_name,
            "safety": d.safety.value,
        }
        for d in report.dishes
    ]
    await on_dishes_extracted(whatsapp_id, dishes_for_context)
```

`extract_dish_names` 函数和 `_DISH_LINE_RE` / `_DISH_NAME_SPLIT_RE` 常量**删除**（schema 后不再需要正则）。

### 2.6 main.py 中 `order N` 改造

```python
# _save_menu_context 签名升级：dishes 类型变 list[dict]
async def _save_dishes(wid: str, dishes: list[dict]) -> None:
    _save_menu_context(app, wid, dishes)

# order N 引用列表序号，从 dict 中拿原文菜名
selected_dishes = [menu_dicts[i] for i in indices]
selected_original_names = [d["original_name"] for d in selected_dishes]
# 传给 phrase_generator
```

`phrase_generator` 不动（已经接受原文菜名）。

### 2.7 影响文件

| 文件 | 改动 |
|---|---|
| `ai_engine.py` | 引入 Pydantic schema；返回 `MenuReport`；prompt 重写（删格式段、加字段说明 + few-shot） |
| `renderer.py` | **新建**。`render_menu_report()` + `_render_dish_line()` |
| `menu_service.py` | 调用 renderer；menu_context 升级；删除 `extract_dish_names` 相关 |
| `main.py` | `order N` 适配 list[dict] |
| `i18n.py` | 新增 `risk_summary_label`、`top3_label`、`dish_list_legend` 三个小标签 + 改动 A 的 2 个 + 改动 C 的 3 个 = 共 **8 个** key × 30 语言 |
| `verify_bot.py` | renderer 单元测试 + 集成测试 |

---

## 3. 改动 C：tell N 命令

### 3.1 命令路由（main.py 文本分支新增）

```python
_TELL_PREFIX = "tell"
_TELL_ARGS_RE = re.compile(r"^\s*tell\s+(\d+)\s*$", re.IGNORECASE)

# 在 order 分支之后、onboarding 兜底之前插入：
if text_lower.startswith(_TELL_PREFIX):
    m = _TELL_ARGS_RE.match(text_raw)
    if not m:
        return _twiml(t("tell_invalid", lang))
    idx = int(m.group(1)) - 1
    menu_dicts = _get_menu_context(app, whatsapp_id)
    if not menu_dicts or idx < 0 or idx >= len(menu_dicts):
        return _twiml(t("tell_no_menu_or_invalid", lang, max_index=len(menu_dicts)))
    dish = menu_dicts[idx]
    background_tasks.add_task(
        _safe_background_run,
        app.state.twilio, whatsapp_id,
        menu_service.generate_dish_lore_and_reply,
        twilio=app.state.twilio,
        whatsapp_id=whatsapp_id,
        dish=dish,
        user_allergens=user_allergens,
        user_lang=lang,
    )
    return _twiml(t("generating_lore", lang, dish=dish["translated_name"]))
```

**不调用 `check_and_reserve_usage`**——`tell N` 不计入每日额度。隐性约束：menu_context 内菜品数本身有限（一般 5-10 道，最多 ~20），30 分钟 TTL 内可调用次数自然受限；要刷量必须先发图（图片仍扣额度），所以滥用路径被卡死。

### 3.2 新模块 `dish_lore.py`

仿照 `phrase_generator.py` 结构：

```python
"""菜品背景知识生成。

按原文菜名 + 译文 + 用户语言调用 Gemini，输出 5 个维度的全景介绍。
"""
from google import genai
from google.genai import errors, types
from config import settings
from ai_engine import _build_http_options
import logging

logger = logging.getLogger(__name__)
_client = genai.Client(api_key=settings.gemini_api_key, http_options=_build_http_options())

_PROMPT_TEMPLATE = """You are a Michelin chef, cultural anthropologist, and travel guide.

Dish: {original_name} (translation: {translated_name})
Output language: {user_lang}
User's allergens: {allergens}

Write a structured introduction in {user_lang}, covering these 5 sections in order. Total length ~1200 characters.

1. *🍳 Ingredients & Cooking* — key ingredients (especially hidden ones), cooking technique, regional variations of preparation
2. *📜 Origin & History* — origin story, evolution, how it became part of the cuisine
3. *🗺️ Regional Style* — how this dish differs across regions/cities/islands (be specific)
4. *🛕 Cultural Context* — religious significance, festive occasions, social rituals, who typically eats it
5. *💡 Traveler Tips* — typical price range, ideal pairings (drinks/sides), hygiene caution if any, ordering etiquette

WhatsApp Formatting Rules:
- Use *bold* for section headers and key terms
- Use _italic_ for cultural / dialectal terms
- DO NOT use markdown headers (# or ##)
- Keep total length under 1300 characters

If this dish potentially conflicts with the user's allergens ({allergens}), end with a one-line *⚠️ Allergen Note*.
"""

async def generate_dish_lore(
    original_name: str,
    translated_name: str,
    user_lang: str,
    allergens: str,
) -> str:
    prompt = _PROMPT_TEMPLATE.format(
        original_name=original_name,
        translated_name=translated_name,
        user_lang=user_lang,
        allergens=allergens or "none specified",
    )
    try:
        response = await _client.aio.models.generate_content(
            model=settings.gemini_model,
            contents=[prompt],
            config=types.GenerateContentConfig(temperature=0.6),
        )
    except errors.APIError as e:
        logger.exception("dish_lore api error code=%s", getattr(e, "code", "?"))
        return "⚠️ 暂时无法获取菜品背景，请稍后重试。"
    except Exception:
        logger.exception("dish_lore unexpected error")
        return "⚠️ 菜品背景生成异常，请稍后重试。"
    return response.text or "⚠️ 未能生成菜品介绍。"
```

注意 `temperature=0.6` 高于菜单分析的 0.3，因为这里需要文化叙事的丰富性。

### 3.3 menu_service 新增包装

```python
async def generate_dish_lore_and_reply(
    twilio: TwilioClient,
    whatsapp_id: str,
    dish: dict,
    user_allergens: str,
    user_lang: str,
) -> None:
    from dish_lore import generate_dish_lore
    report = await generate_dish_lore(
        original_name=dish["original_name"],
        translated_name=dish["translated_name"],
        user_lang=user_lang,
        allergens=user_allergens,
    )
    await send_whatsapp(twilio, whatsapp_id, report)
```

### 3.4 新 i18n key（属于附录 A）

| key | 用途 |
|---|---|
| `generating_lore` | "📖 正在为你介绍《{dish}》..." 触发 ACK |
| `tell_invalid` | 参数错误 |
| `tell_no_menu_or_invalid` | 上下文丢失或越界 |

### 3.5 影响文件

- `dish_lore.py`：**新建**
- `menu_service.py`：新增 `generate_dish_lore_and_reply`
- `main.py`：新增 `tell N` 路由
- `i18n.py`：3 个新 key × 30 语言
- `verify_bot.py`：3 个新测试

---

## 4. 主标 / 副标 / 标签体系汇总

| 类别 | 取值 | 渲染 |
|---|---|---|
| **主标（安全）** | `safe` / `caution` / `unsafe` | `✅` / `⚠️` / `❌` |
| **属性标签** | `Vegan` / `Vegetarian` / `Halal` / `Kosher` / `GF` / `DF` / `NF` | `[Vegan]` `[Halal]` `[GF]` 英文方括号包裹 |
| **过敏原 emoji** | 由 Gemini 在 `allergen_emojis` 字段返回 | `🥜`（坚果）`🦐`（虾）`🥛`（乳）`🌾`（麸质）`🐟`（鱼）`🥚`（蛋）`🦀`（贝）— 重复表示更多/更强 |
| **辣度** | `spice_level` 0-3 | `""` / `🌶️` / `🌶️🌶️` / `🌶️🌶️🌶️` |
| **推荐星** | `is_top_pick` bool | 末尾加 `🌟` |

属性标签为什么用英文：跨语言一致性 + 国际餐饮通用 + 比单 emoji 含义明确（用户提的反馈）。

---

## 5. menu_context 升级

- 类型：`dict[str, tuple[float, list[str]]]` → `dict[str, tuple[float, list[dict]]]`
- 字典字段：`seq`, `original_number`, `original_name`, `translated_name`, `safety`
- TTL：保持 30 分钟不变
- 部署：**不特殊处理老格式**。menu_context 是进程内存，重启即清空；上线后老用户即便 30 分钟内发 `order N`，由于 menu_context 已空，会落到 `t("no_recent_menu", lang)` 提示路径，自然引导重发图片，不会报错。

---

## 6. 影响文件清单（汇总）

| 文件 | 类型 | 改动概要 |
|---|---|---|
| `ai_engine.py` | 改 | Pydantic schema + response_schema + prompt 重写 |
| `renderer.py` | **新** | MenuReport → WhatsApp markdown |
| `dish_lore.py` | **新** | 菜品全维度背景生成 |
| `menu_service.py` | 改 | 调 renderer；menu_context 升级；新增 `generate_dish_lore_and_reply`；删除 `extract_dish_names` |
| `main.py` | 改 | 新老用户 onboarding 分支；`order N` 适配 list[dict]；新增 `tell N` 路由 |
| `i18n.py` | 改 | 新增 8 个 key × 30 语言 = 240 条 |
| `verify_bot.py` | 改 | 新增 11 个测试 case |
| `pyproject.toml` | 可能改 | 已含 pydantic（确认） |

---

## 7. 测试覆盖

### 7.1 集成测试（verify_bot.py）

1. **新用户首发文本**：响应含 `photo_tips_full` 的关键 marker
2. **新用户首发图片**：BackgroundTasks 调用序列中先 send onboarding 再 send report（mock 验证顺序）
3. **老用户文本 onboarding**：响应含 `photo_tips_short`、不含 `photo_tips_full`
4. **menu_context 升级**：图片分析完成后存进 menu_context 的是 dict 列表，含 `original_name` 字段
5. **`order N` 兼容升级**：menu_context 为 dict 列表时，`order 1` 仍能生成话术（mock phrase_generator）
6. **`tell 1` 命中**：菜品存在 → 调度 BackgroundTasks 中 `generate_dish_lore_and_reply`，TwiML 返回 `generating_lore`
7. **`tell 99` 越界**：返回 `tell_no_menu_or_invalid`
8. **`tell abc` 参数错误**：返回 `tell_invalid`
9. **`tell 1` 无菜单上下文**：menu_context 空时返回 `tell_no_menu_or_invalid`
10. **`tell N` 不扣额度**：限额已耗尽时 `tell N` 仍正常工作（验证不调 `check_and_reserve_usage`）
11. **图片仍扣额度**：限额 0 时图片返回 `limit_reached`

### 7.2 单元测试（新增 `test_renderer.py` 或合并到 verify_bot.py）

- 构造 `MenuReport` fixture：含 3 道菜（safe/caution/unsafe 各一）+ 1 道有原编号 + 1 道无原编号 + 1 道带辣度 + 1 道是 top_pick
- 调 `render_menu_report` 验证关键片段：`#5`、`*Nasi Goreng*`、`[Vegan]`、`🌶️🌶️`、`🌟`、`(≈ 23 CNY)`

### 7.3 真实数据回归

- 上线前用 3 张真实菜单图（印尼/泰国/日本各一）跑端到端，人工验证：
  - 编号是否正确捕捉
  - 原文菜名拼写
  - 属性标签合理性
  - TOP 3 推荐质量

---

## 8. 风险与回退

| 风险 | 概率 | 影响 | 应对 |
|---|---|---|---|
| Gemini schema 输出偶发字段缺失 | 中 | 渲染失败 | Pydantic 字段大量 `default=`；缺失时降级渲染 |
| `tell N` 单次 Gemini 调用没有额度保护 | 低 | 成本异常 | 隐性约束：menu_context 内菜品数有限 + 必须先发图 |
| renderer 字符数超 1500 | 中 | 消息被拆 | `send_whatsapp` 已有自动分段；prompt 仍约束 top 10 |
| Gemini 不返回原始编号（识别失败） | 中 | original_number 为空 | 字段 `default=None`；模板自动省略 `#N` |
| 原文菜名含 `*` 破坏 markdown | 极低 | 加粗范围错乱 | 渲染时 escape `*`（实测罕见，YAGNI 可暂不做） |
| 30 语言翻译质量不一 | 低 | 部分语言文案生硬 | 附录 A 直接给出全套翻译，可在 PR review 时调整 |
| menu_context 升级期老 dict | 极低 | 内存进程重启清空 | 不特殊处理 |

### 回退方案

如 schema 化在生产中出现稳定性问题（如 Gemini 频繁不遵循 schema），回退分两层：

1. **小回退**：把 `response_schema` 拿掉，让模型回到自然语言输出 + 用 prompt 强约束格式 + 重新启用正则 `extract_dish_names`
2. **大回退**：revert 整个 PR，恢复旧版（无 onboarding、无 tell N、无 schema）

代码组织上，建议把 schema 引入的改动放在 git 单一 commit，方便 revert。

---

## 9. 实现顺序

按"最小化中间状态、每步独立可测"原则切分：

1. **Step 1 · i18n 基建**：新增 8 个 key × 30 语言（附录 A 直接复制）→ 跑一遍 i18n 单元测试（fallback 不退化）
2. **Step 2 · schema + renderer**：定义 Pydantic 模型 + 新建 renderer.py + 单元测试 → 此时 ai_engine 还没接入，可独立 review
3. **Step 3 · ai_engine 接入 schema**：改造 `analyze_menu_with_allergens` 用 response_schema + 重写 prompt → 跑真实菜单图回归
4. **Step 4 · menu_service + main.py order 适配**：调 renderer + menu_context 升级 + 删除旧 extract_dish_names → 验证 `order N` 仍工作
5. **Step 5 · onboarding 分支**：main.py 新老用户区分 + 图片路径多发 onboarding 消息 → 集成测试
6. **Step 6 · tell N 命令**：新建 dish_lore.py + main.py 路由 + menu_service 包装 → 集成测试
7. **Step 7 · 端到端回归**：3 张真实菜单图跑通；上线

每个 step 独立 commit，便于 revert。

---

## 附录 A：8 个新 i18n key × 30 语言完整翻译

> 直接复制到 `i18n.py` 的 `_TEMPLATES` dict 中即可。占位符 `{dish}` `{max_index}` 保留。

### A.1 `photo_tips_full`

```python
"photo_tips_full": {
    "en": "\n\n📷 *Photo Tips for Best Results*\n- Capture the *full page*, not just one corner\n- For multi-page menus, send *each page separately*\n- Ensure *good lighting* and clear text\n- Hold the camera *straight* on the menu\n- *Avoid glare* on laminated menus (tilt slightly)\n- Don't let fingers / dishes / shadows cover dish names",
    "zh": "\n\n📷 *拍出好菜单的小技巧*\n- 拍 *整页* 菜单，不要只拍一角\n- 多页菜单请 *分别拍多张* 发过来\n- 光线充足，文字 *清晰可读*\n- 角度尽量 *正对* 菜单,避免透视变形\n- 覆膜菜单注意 *避免反光*（侧一点拍）\n- 别让手指 / 餐具 / 阴影遮住菜名",
    "zh-tw": "\n\n📷 *拍出好菜單的小技巧*\n- 拍 *整頁* 菜單，不要只拍一角\n- 多頁菜單請 *分別拍多張* 傳過來\n- 光線充足，文字 *清晰可讀*\n- 角度盡量 *正對* 菜單，避免透視變形\n- 覆膜菜單注意 *避免反光*（側一點拍）\n- 別讓手指 / 餐具 / 陰影遮住菜名",
    "ja": "\n\n📷 *メニュー撮影のコツ*\n- メニューは *全ページ* を撮影、一部だけNG\n- 複数ページは *1枚ずつ* 送ってください\n- *明るい場所* で文字をはっきり\n- メニューに *正対* して撮影（傾けない）\n- ラミネート加工は *反射に注意*（少し角度をつける）\n- 指 / 食器 / 影で料理名を隠さない",
    "ko": "\n\n📷 *메뉴 사진 잘 찍는 팁*\n- *전체 페이지* 를 촬영, 일부만 찍지 마세요\n- 여러 페이지면 *각각 따로* 보내주세요\n- *밝은 곳* 에서 글자가 선명하게\n- 카메라를 메뉴와 *수직* 으로\n- 코팅 메뉴는 *반사 주의*（살짝 비스듬히）\n- 손가락 / 식기 / 그림자로 음식명 가리지 않기",
    "es": "\n\n📷 *Consejos para una buena foto*\n- Captura la *página completa*, no solo una esquina\n- Para menús de varias páginas, envía *cada página por separado*\n- Asegúrate de tener *buena iluminación* y texto legible\n- Mantén la cámara *recta* sobre el menú\n- *Evita reflejos* en menús plastificados (inclínalo un poco)\n- No cubras los nombres con dedos / platos / sombras",
    "de": "\n\n📷 *Foto-Tipps für beste Ergebnisse*\n- Fotografiere die *ganze Seite*, nicht nur eine Ecke\n- Bei mehrseitigen Menüs, sende *jede Seite einzeln*\n- Achte auf *gute Beleuchtung* und lesbaren Text\n- Halte die Kamera *gerade* über dem Menü\n- *Vermeide Reflexionen* bei laminierten Menüs (leicht kippen)\n- Keine Finger / Geschirr / Schatten über den Gerichtnamen",
    "fr": "\n\n📷 *Conseils photo pour de bons résultats*\n- Capturez la *page entière*, pas juste un coin\n- Pour les menus multipages, envoyez *chaque page séparément*\n- Assurez-vous d'avoir un *bon éclairage* et un texte lisible\n- Tenez l'appareil *droit* au-dessus du menu\n- *Évitez les reflets* sur les menus plastifiés (inclinez légèrement)\n- Ne laissez pas doigts / plats / ombres couvrir les noms",
    "ru": "\n\n📷 *Советы по фото меню*\n- Снимайте *всю страницу*, а не только угол\n- Для многостраничных меню — *каждая страница отдельно*\n- Обеспечьте *хорошее освещение* и чёткий текст\n- Держите камеру *прямо* над меню\n- *Избегайте бликов* на ламинированных меню (наклоните слегка)\n- Не закрывайте названия пальцами / посудой / тенями",
    "it": "\n\n📷 *Consigli foto per buoni risultati*\n- Inquadra la *pagina intera*, non solo un angolo\n- Per menu con più pagine, invia *ogni pagina separatamente*\n- Assicurati di avere *buona illuminazione* e testo chiaro\n- Tieni la fotocamera *dritta* sul menu\n- *Evita riflessi* sui menu plastificati (inclina leggermente)\n- Non coprire i nomi con dita / piatti / ombre",
    "pt": "\n\n📷 *Dicas para boas fotos do menu*\n- Capture a *página inteira*, não só um canto\n- Para menus de várias páginas, envie *cada página separadamente*\n- Garanta *boa iluminação* e texto legível\n- Mantenha a câmera *reta* sobre o menu\n- *Evite reflexos* em menus plastificados (incline um pouco)\n- Não cubra os nomes com dedos / pratos / sombras",
    "nl": "\n\n📷 *Foto-tips voor de beste resultaten*\n- Fotografeer de *hele pagina*, niet alleen een hoek\n- Stuur bij meerdere pagina's *elke pagina apart*\n- Zorg voor *goede belichting* en leesbare tekst\n- Houd de camera *recht* boven het menu\n- *Vermijd weerspiegeling* bij gelamineerde menu's (iets schuin houden)\n- Geen vingers / borden / schaduwen over de namen",
    "pl": "\n\n📷 *Wskazówki fotograficzne*\n- Sfotografuj *całą stronę*, nie tylko róg\n- Przy menu wielostronicowym, wyślij *każdą stronę osobno*\n- Zadbaj o *dobre oświetlenie* i czytelny tekst\n- Trzymaj aparat *prosto* nad menu\n- *Unikaj odbić* na laminowanych menu (przechyl lekko)\n- Nie zasłaniaj nazw palcami / naczyniami / cieniem",
    "sv": "\n\n📷 *Fototips för bästa resultat*\n- Fota *hela sidan*, inte bara ett hörn\n- Vid flersidiga menyer, skicka *varje sida separat*\n- Säkerställ *bra ljus* och tydlig text\n- Håll kameran *rakt* över menyn\n- *Undvik reflexer* på laminerade menyer (luta lite)\n- Låt inte fingrar / tallrikar / skuggor täcka namn",
    "da": "\n\n📷 *Fototips til de bedste resultater*\n- Tag billede af *hele siden*, ikke kun et hjørne\n- Ved menuer på flere sider, send *hver side separat*\n- Sørg for *godt lys* og tydelig tekst\n- Hold kameraet *lige* over menuen\n- *Undgå reflekser* på laminerede menuer (vip lidt)\n- Lad ikke fingre / tallerkener / skygger dække navnene",
    "no": "\n\n📷 *Fototips for best resultat*\n- Ta bilde av *hele siden*, ikke bare et hjørne\n- Ved flersidige menyer, send *hver side hver for seg*\n- Sørg for *godt lys* og tydelig tekst\n- Hold kameraet *rett* over menyen\n- *Unngå refleksjoner* på laminerte menyer (vipp litt)\n- La ikke fingre / tallerkener / skygger dekke navnene",
    "fi": "\n\n📷 *Kuvausvinkit parhaaseen tulokseen*\n- Kuvaa *koko sivu*, ei vain kulmaa\n- Monisivuisissa menuissa, lähetä *jokainen sivu erikseen*\n- Varmista *hyvä valaistus* ja selkeä teksti\n- Pidä kamera *suorassa* menun yllä\n- *Vältä heijastuksia* laminoiduissa menuissa (kallista hieman)\n- Sormet / astiat / varjot eivät saa peittää nimiä",
    "cs": "\n\n📷 *Tipy pro nejlepší fotky*\n- Vyfotografujte *celou stránku*, ne jen roh\n- U vícestránkových menu pošlete *každou stránku zvlášť*\n- Zajistěte *dobré osvětlení* a čitelný text\n- Držte fotoaparát *rovně* nad menu\n- *Vyhněte se odleskům* u laminovaných menu (mírně nakloňte)\n- Prsty / nádobí / stíny ať nezakrývají názvy",
    "hu": "\n\n📷 *Fotózási tippek a legjobb eredményhez*\n- Fotózd le a *teljes oldalt*, ne csak egy sarkot\n- Több oldalas menünél, küldd *minden oldalt külön*\n- Biztosíts *jó megvilágítást* és olvasható szöveget\n- Tartsd a kamerát *egyenesen* a menü felett\n- *Kerüld a tükröződést* laminált menüknél (kicsit döntsd)\n- Ne takarják ujjak / tányérok / árnyékok a neveket",
    "el": "\n\n📷 *Συμβουλές φωτογραφίας μενού*\n- Τραβήξτε *όλη τη σελίδα*, όχι μόνο μια γωνία\n- Σε μενού πολλών σελίδων, στείλτε *κάθε σελίδα ξεχωριστά*\n- Διασφαλίστε *καλό φωτισμό* και ευανάγνωστο κείμενο\n- Κρατήστε την κάμερα *ίσια* πάνω από το μενού\n- *Αποφύγετε αντανακλάσεις* σε πλαστικοποιημένα μενού (γείρτε ελαφρώς)\n- Μην καλύπτετε τα ονόματα με δάχτυλα / πιάτα / σκιές",
    "tr": "\n\n📷 *En İyi Sonuç için Fotoğraf İpuçları*\n- *Tam sayfayı* çekin, sadece bir köşeyi değil\n- Çok sayfalı menülerde *her sayfayı ayrı ayrı* gönderin\n- *İyi aydınlatma* ve okunaklı metin sağlayın\n- Kamerayı menüye *dik* tutun\n- Laminantlı menülerde *parlama önleyin* (hafif eğin)\n- Parmaklar / tabaklar / gölgeler isimleri kapatmasın",
    "uk": "\n\n📷 *Поради для фото меню*\n- Фотографуйте *всю сторінку*, не лише кут\n- Для багатосторінкових меню, надсилайте *кожну сторінку окремо*\n- Забезпечте *гарне освітлення* і чіткий текст\n- Тримайте камеру *прямо* над меню\n- *Уникайте відблисків* на ламінованих меню (нахиліть трохи)\n- Не закривайте назви пальцями / посудом / тінями",
    "ar": "\n\n📷 *نصائح للحصول على أفضل صورة*\n- التقط *الصفحة كاملة*، وليس زاوية واحدة فقط\n- لقوائم متعددة الصفحات، أرسل *كل صفحة على حدة*\n- تأكد من *إضاءة جيدة* ونص واضح\n- أمسك الكاميرا *مستقيمة* فوق القائمة\n- *تجنب الانعكاسات* في القوائم المغلفة (أمل قليلاً)\n- لا تغطِّ الأسماء بالأصابع / الأطباق / الظلال",
    "he": "\n\n📷 *טיפים לצילום תפריט*\n- צלם את *העמוד המלא*, לא רק פינה\n- בתפריטים מרובי עמודים, שלח *כל עמוד בנפרד*\n- ודא *תאורה טובה* וטקסט קריא\n- החזק את המצלמה *ישר* מעל התפריט\n- *הימנע מהשתקפויות* בתפריטים מצופים (הטה מעט)\n- אל תכסה שמות באצבעות / כלים / צללים",
    "hi": "\n\n📷 *बेहतर तस्वीर के लिए सुझाव*\n- *पूरा पेज* कैप्चर करें, सिर्फ कोना नहीं\n- कई पन्नों के मेनू के लिए *हर पेज अलग-अलग* भेजें\n- *अच्छी रोशनी* और साफ टेक्स्ट सुनिश्चित करें\n- कैमरा मेनू पर *सीधा* रखें\n- लैमिनेटेड मेनू पर *चमक से बचें* (थोड़ा झुकाएं)\n- उंगलियां / बर्तन / छाया नाम न ढकें",
    "vi": "\n\n📷 *Mẹo chụp ảnh thực đơn*\n- Chụp *toàn bộ trang*, không chỉ góc\n- Với thực đơn nhiều trang, gửi *từng trang riêng*\n- Đảm bảo *ánh sáng tốt* và chữ rõ ràng\n- Giữ máy ảnh *thẳng* trên thực đơn\n- *Tránh phản chiếu* ở thực đơn cán nilon (nghiêng nhẹ)\n- Đừng để ngón tay / đĩa / bóng che tên món",
    "th": "\n\n📷 *เคล็ดลับถ่ายเมนูให้ดี*\n- ถ่าย *ทั้งหน้า* ไม่ใช่แค่มุมเดียว\n- เมนูหลายหน้า ส่ง *ทีละหน้า* แยกกัน\n- *แสงสว่างเพียงพอ* และตัวอักษรชัด\n- ถือกล้อง *ตรง* เหนือเมนู\n- เมนูเคลือบพลาสติก *เลี่ยงแสงสะท้อน* (เอียงนิด)\n- อย่าให้นิ้ว / จาน / เงา บังชื่ออาหาร",
    "id": "\n\n📷 *Tips Foto Menu yang Bagus*\n- Foto *seluruh halaman*, bukan hanya sudut\n- Untuk menu banyak halaman, kirim *setiap halaman terpisah*\n- Pastikan *pencahayaan baik* dan teks jelas\n- Pegang kamera *lurus* di atas menu\n- *Hindari pantulan* pada menu laminating (miringkan sedikit)\n- Jangan tutupi nama dengan jari / piring / bayangan",
    "ms": "\n\n📷 *Tip Foto Menu Terbaik*\n- Tangkap *seluruh halaman*, bukan hanya sudut\n- Untuk menu berbilang halaman, hantar *setiap halaman berasingan*\n- Pastikan *pencahayaan baik* dan teks jelas\n- Pegang kamera *lurus* di atas menu\n- *Elakkan pantulan* pada menu berlamina (condongkan sedikit)\n- Jangan tutup nama dengan jari / pinggan / bayang",
    "tl": "\n\n📷 *Mga Tip sa Pagkuha ng Litrato ng Menu*\n- Kunan ang *buong pahina*, hindi lamang sulok\n- Sa maraming pahinang menu, ipadala *bawat pahina nang hiwalay*\n- Siguraduhing *maayos ang ilaw* at malinaw ang text\n- Panatilihing *tuwid* ang camera sa ibabaw ng menu\n- *Iwasan ang glare* sa laminadong menu (ikiling nang konti)\n- Huwag takpan ang pangalan ng daliri / plato / anino",
},
```

### A.2 `photo_tips_short`

```python
"photo_tips_short": {
    "en": "\n_💡 Photo tip: full page · good light · avoid glare_",
    "zh": "\n_💡 拍照小贴士：整页 · 光线足 · 避免反光_",
    "zh-tw": "\n_💡 拍照小貼士：整頁 · 光線足 · 避免反光_",
    "ja": "\n_💡 撮影のコツ：全ページ · 明るく · 反射回避_",
    "ko": "\n_💡 촬영 팁: 전체 페이지 · 밝은 빛 · 반사 주의_",
    "es": "\n_💡 Foto: página completa · buena luz · sin reflejos_",
    "de": "\n_💡 Foto-Tipp: ganze Seite · gutes Licht · keine Reflexe_",
    "fr": "\n_💡 Photo : page entière · bonne lumière · sans reflet_",
    "ru": "\n_💡 Фото: вся страница · хороший свет · без бликов_",
    "it": "\n_💡 Foto: pagina intera · buona luce · niente riflessi_",
    "pt": "\n_💡 Foto: página inteira · boa luz · sem reflexos_",
    "nl": "\n_💡 Foto: hele pagina · goed licht · geen weerspiegeling_",
    "pl": "\n_💡 Foto: cała strona · dobre światło · bez odbić_",
    "sv": "\n_💡 Foto: hela sidan · bra ljus · inga reflexer_",
    "da": "\n_💡 Foto: hele siden · godt lys · ingen reflekser_",
    "no": "\n_💡 Foto: hele siden · godt lys · ingen refleks_",
    "fi": "\n_💡 Kuva: koko sivu · hyvä valo · ei heijastuksia_",
    "cs": "\n_💡 Foto: celá strana · dobré světlo · bez odlesků_",
    "hu": "\n_💡 Fotó: teljes oldal · jó fény · tükröződés nélkül_",
    "el": "\n_💡 Φωτό: όλη η σελίδα · καλό φως · χωρίς αντανακλάσεις_",
    "tr": "\n_💡 Foto: tam sayfa · iyi ışık · parlama yok_",
    "uk": "\n_💡 Фото: вся сторінка · гарне світло · без відблисків_",
    "ar": "\n_💡 الصورة: صفحة كاملة · إضاءة جيدة · بدون انعكاسات_",
    "he": "\n_💡 צילום: עמוד מלא · אור טוב · ללא השתקפויות_",
    "hi": "\n_💡 फोटो: पूरा पेज · अच्छी रोशनी · चमक से बचें_",
    "vi": "\n_💡 Ảnh: cả trang · đủ sáng · tránh phản chiếu_",
    "th": "\n_💡 ถ่ายภาพ: เต็มหน้า · แสงพอ · เลี่ยงแสงสะท้อน_",
    "id": "\n_💡 Foto: halaman penuh · cahaya cukup · hindari pantulan_",
    "ms": "\n_💡 Foto: halaman penuh · cahaya cukup · elak pantulan_",
    "tl": "\n_💡 Litrato: buong pahina · sapat na ilaw · walang glare_",
},
```

### A.3 `generating_lore`

```python
"generating_lore": {
    "en": "📖 *Looking into \"{dish}\"*\n_About 5-10 seconds..._",
    "zh": "📖 *正在为你介绍《{dish}》*\n_约需 5-10 秒..._",
    "zh-tw": "📖 *正在為你介紹《{dish}》*\n_約需 5-10 秒..._",
    "ja": "📖 *「{dish}」について調べています*\n_約5-10秒..._",
    "ko": "📖 *\"{dish}\" 정보 찾는 중*\n_약 5-10초..._",
    "es": "📖 *Investigando \"{dish}\"*\n_Unos 5-10 segundos..._",
    "de": "📖 *Recherchiere \"{dish}\"*\n_Etwa 5-10 Sekunden..._",
    "fr": "📖 *Recherche sur \"{dish}\"*\n_Environ 5-10 secondes..._",
    "ru": "📖 *Изучаю \"{dish}\"*\n_Около 5-10 секунд..._",
    "it": "📖 *Indago su \"{dish}\"*\n_Circa 5-10 secondi..._",
    "pt": "📖 *Pesquisando \"{dish}\"*\n_Cerca de 5-10 segundos..._",
    "nl": "📖 *Onderzoek naar \"{dish}\"*\n_Ongeveer 5-10 seconden..._",
    "pl": "📖 *Badam \"{dish}\"*\n_Około 5-10 sekund..._",
    "sv": "📖 *Tittar närmare på \"{dish}\"*\n_Cirka 5-10 sekunder..._",
    "da": "📖 *Ser nærmere på \"{dish}\"*\n_Cirka 5-10 sekunder..._",
    "no": "📖 *Ser nærmere på \"{dish}\"*\n_Cirka 5-10 sekunder..._",
    "fi": "📖 *Tutkin \"{dish}\"*\n_Noin 5-10 sekuntia..._",
    "cs": "📖 *Zjišťuji o \"{dish}\"*\n_Asi 5-10 sekund..._",
    "hu": "📖 *\"{dish}\" után nézek*\n_Kb. 5-10 másodperc..._",
    "el": "📖 *Ψάχνω για το \"{dish}\"*\n_Περίπου 5-10 δευτερόλεπτα..._",
    "tr": "📖 *\"{dish}\" araştırılıyor*\n_Yaklaşık 5-10 saniye..._",
    "uk": "📖 *Досліджую \"{dish}\"*\n_Близько 5-10 секунд..._",
    "ar": "📖 *أبحث عن \"{dish}\"*\n_حوالي 5-10 ثوانٍ..._",
    "he": "📖 *מחפש מידע על \"{dish}\"*\n_כ-5-10 שניות..._",
    "hi": "📖 *\"{dish}\" के बारे में जानकारी देख रहा हूं*\n_लगभग 5-10 सेकंड..._",
    "vi": "📖 *Đang tìm hiểu về \"{dish}\"*\n_Khoảng 5-10 giây..._",
    "th": "📖 *กำลังค้นหาข้อมูล \"{dish}\"*\n_ประมาณ 5-10 วินาที..._",
    "id": "📖 *Mencari informasi \"{dish}\"*\n_Sekitar 5-10 detik..._",
    "ms": "📖 *Mencari maklumat \"{dish}\"*\n_Kira-kira 5-10 saat..._",
    "tl": "📖 *Hinahanap ang impormasyon ng \"{dish}\"*\n_Mga 5-10 segundo..._",
},
```

### A.4 `tell_invalid`

```python
"tell_invalid": {
    "en": "⚠️ Invalid format. Use `tell 1` to learn about dish #1 from the recent menu.",
    "zh": "⚠️ 格式错误。请发送 `tell 1` 来了解最近菜单中的第 1 道菜。",
    "zh-tw": "⚠️ 格式錯誤。請傳送 `tell 1` 來了解最近菜單中的第 1 道菜。",
    "ja": "⚠️ 形式が違います。`tell 1` で最近のメニューの1番目について教えます。",
    "ko": "⚠️ 형식 오류. 최근 메뉴의 1번 음식을 알아보려면 `tell 1` 을 보내세요.",
    "es": "⚠️ Formato inválido. Usa `tell 1` para conocer el plato #1 del menú reciente.",
    "de": "⚠️ Ungültiges Format. Verwende `tell 1` für Gericht #1 aus dem letzten Menü.",
    "fr": "⚠️ Format invalide. Utilisez `tell 1` pour en savoir plus sur le plat #1 du menu récent.",
    "ru": "⚠️ Неверный формат. Используйте `tell 1` для информации о блюде #1 из недавнего меню.",
    "it": "⚠️ Formato non valido. Usa `tell 1` per conoscere il piatto #1 del menu recente.",
    "pt": "⚠️ Formato inválido. Use `tell 1` para conhecer o prato #1 do menu recente.",
    "nl": "⚠️ Ongeldig formaat. Gebruik `tell 1` om gerecht #1 uit het recente menu te leren kennen.",
    "pl": "⚠️ Nieprawidłowy format. Użyj `tell 1`, aby poznać danie #1 z ostatniego menu.",
    "sv": "⚠️ Ogiltigt format. Använd `tell 1` för att lära dig om rätt #1 från senaste menyn.",
    "da": "⚠️ Ugyldigt format. Brug `tell 1` for at lære om ret #1 fra den seneste menu.",
    "no": "⚠️ Ugyldig format. Bruk `tell 1` for å lære om rett #1 fra siste meny.",
    "fi": "⚠️ Virheellinen muoto. Käytä `tell 1` saadaksesi tietoa annoksesta #1 viimeisestä menusta.",
    "cs": "⚠️ Neplatný formát. Použijte `tell 1` pro informace o pokrmu #1 z nedávného menu.",
    "hu": "⚠️ Érvénytelen formátum. Használd a `tell 1`-et az utolsó menü #1-es ételéről.",
    "el": "⚠️ Μη έγκυρη μορφή. Χρησιμοποιήστε `tell 1` για το πιάτο #1 από το πρόσφατο μενού.",
    "tr": "⚠️ Geçersiz format. Son menüdeki #1 yemeği öğrenmek için `tell 1` kullanın.",
    "uk": "⚠️ Невірний формат. Використовуйте `tell 1`, щоб дізнатись про страву #1 з останнього меню.",
    "ar": "⚠️ تنسيق غير صحيح. استخدم `tell 1` لمعرفة الطبق #1 من القائمة الأخيرة.",
    "he": "⚠️ פורמט לא תקין. השתמש ב-`tell 1` כדי ללמוד על מנה #1 מהתפריט האחרון.",
    "hi": "⚠️ अमान्य प्रारूप। हाल के मेनू के व्यंजन #1 के बारे में जानने के लिए `tell 1` भेजें।",
    "vi": "⚠️ Định dạng không hợp lệ. Dùng `tell 1` để biết về món #1 trong thực đơn gần đây.",
    "th": "⚠️ รูปแบบไม่ถูกต้อง ใช้ `tell 1` เพื่อดูข้อมูลเมนู #1 จากเมนูล่าสุด",
    "id": "⚠️ Format tidak valid. Gunakan `tell 1` untuk mengetahui menu #1 dari menu terbaru.",
    "ms": "⚠️ Format tidak sah. Gunakan `tell 1` untuk mengetahui menu #1 dari menu terkini.",
    "tl": "⚠️ Maling format. Gamitin ang `tell 1` para malaman ang ulam #1 mula sa pinakabagong menu.",
},
```

### A.5 `tell_no_menu_or_invalid`

```python
"tell_no_menu_or_invalid": {
    "en": "⚠️ No recent menu, or number out of range (1-{max_index}). Send a menu photo first.",
    "zh": "⚠️ 没有最近的菜单，或编号超出范围 (1-{max_index})。请先发菜单照片。",
    "zh-tw": "⚠️ 沒有最近的菜單，或編號超出範圍 (1-{max_index})。請先傳菜單照片。",
    "ja": "⚠️ 最近のメニューがない、または番号が範囲外 (1-{max_index})。まずメニューを送ってください。",
    "ko": "⚠️ 최근 메뉴 없음, 또는 번호 범위 초과 (1-{max_index}). 먼저 메뉴 사진을 보내세요.",
    "es": "⚠️ Sin menú reciente, o número fuera de rango (1-{max_index}). Envía una foto del menú primero.",
    "de": "⚠️ Kein aktuelles Menü oder Nummer außerhalb des Bereichs (1-{max_index}). Sende zuerst ein Menüfoto.",
    "fr": "⚠️ Pas de menu récent ou numéro hors de portée (1-{max_index}). Envoyez d'abord une photo du menu.",
    "ru": "⚠️ Нет недавнего меню или номер вне диапазона (1-{max_index}). Сначала отправьте фото меню.",
    "it": "⚠️ Nessun menu recente, o numero fuori range (1-{max_index}). Invia prima una foto del menu.",
    "pt": "⚠️ Sem menu recente, ou número fora do intervalo (1-{max_index}). Envie uma foto do menu primeiro.",
    "nl": "⚠️ Geen recent menu, of nummer buiten bereik (1-{max_index}). Stuur eerst een menufoto.",
    "pl": "⚠️ Brak ostatniego menu, lub numer poza zakresem (1-{max_index}). Najpierw wyślij zdjęcie menu.",
    "sv": "⚠️ Ingen senaste meny, eller nummer utanför intervall (1-{max_index}). Skicka först ett menyfoto.",
    "da": "⚠️ Ingen seneste menu, eller nummer uden for området (1-{max_index}). Send først et menubillede.",
    "no": "⚠️ Ingen siste meny, eller nummer utenfor området (1-{max_index}). Send først et menybilde.",
    "fi": "⚠️ Ei viimeisintä menua, tai numero alueen ulkopuolella (1-{max_index}). Lähetä ensin kuva menusta.",
    "cs": "⚠️ Žádné nedávné menu, nebo číslo mimo rozsah (1-{max_index}). Pošlete nejprve fotku menu.",
    "hu": "⚠️ Nincs friss menü, vagy a szám tartományon kívül (1-{max_index}). Először küldj menüfotót.",
    "el": "⚠️ Δεν υπάρχει πρόσφατο μενού, ή αριθμός εκτός εύρους (1-{max_index}). Στείλτε πρώτα φωτό του μενού.",
    "tr": "⚠️ Yakın zamanda menü yok, veya numara aralık dışı (1-{max_index}). Önce menü fotoğrafı gönderin.",
    "uk": "⚠️ Немає недавнього меню, або номер поза діапазоном (1-{max_index}). Спочатку надішліть фото меню.",
    "ar": "⚠️ لا توجد قائمة حديثة، أو الرقم خارج النطاق (1-{max_index}). أرسل صورة القائمة أولاً.",
    "he": "⚠️ אין תפריט אחרון, או מספר מחוץ לטווח (1-{max_index}). שלח תחילה תמונת תפריט.",
    "hi": "⚠️ कोई हालिया मेनू नहीं, या नंबर सीमा से बाहर (1-{max_index})। पहले मेनू की फोटो भेजें।",
    "vi": "⚠️ Không có thực đơn gần đây, hoặc số ngoài phạm vi (1-{max_index}). Gửi ảnh thực đơn trước.",
    "th": "⚠️ ไม่มีเมนูล่าสุด หรือหมายเลขเกินช่วง (1-{max_index}) กรุณาส่งภาพเมนูก่อน",
    "id": "⚠️ Tidak ada menu terbaru, atau nomor di luar rentang (1-{max_index}). Kirim foto menu dulu.",
    "ms": "⚠️ Tiada menu terkini, atau nombor di luar julat (1-{max_index}). Hantar foto menu dahulu.",
    "tl": "⚠️ Walang kamakailang menu, o numero labas sa saklaw (1-{max_index}). Magpadala muna ng litrato ng menu.",
},
```

### A.6 `dish_list_legend`

```python
"dish_list_legend": {
    "en": "\n_💡 #N = original menu number · Send `order 1,3` for ordering phrases · Send `tell 1` for dish background_",
    "zh": "\n_💡 #N = 菜单原编号 · 发送 `order 1,3` 获取点餐话术 · 发送 `tell 1` 了解菜品背景_",
    "zh-tw": "\n_💡 #N = 菜單原編號 · 傳送 `order 1,3` 取得點餐話術 · 傳送 `tell 1` 了解菜品背景_",
    "ja": "\n_💡 #N = メニュー番号 · `order 1,3` で注文フレーズ · `tell 1` で料理の背景_",
    "ko": "\n_💡 #N = 메뉴 원본 번호 · `order 1,3` 주문 문구 · `tell 1` 음식 배경_",
    "es": "\n_💡 #N = número original del menú · Envía `order 1,3` para frases de pedido · `tell 1` para info del plato_",
    "de": "\n_💡 #N = ursprüngliche Menünummer · `order 1,3` für Bestellsätze · `tell 1` für Gerichtshintergrund_",
    "fr": "\n_💡 #N = numéro original du menu · `order 1,3` pour phrases de commande · `tell 1` pour le contexte du plat_",
    "ru": "\n_💡 #N = оригинальный номер меню · `order 1,3` фразы заказа · `tell 1` контекст блюда_",
    "it": "\n_💡 #N = numero originale del menu · `order 1,3` per frasi di ordinazione · `tell 1` per contesto piatto_",
    "pt": "\n_💡 #N = número original do menu · `order 1,3` para frases de pedido · `tell 1` para contexto do prato_",
    "nl": "\n_💡 #N = origineel menunummer · `order 1,3` voor bestelzinnen · `tell 1` voor gerechtsachtergrond_",
    "pl": "\n_💡 #N = oryginalny numer w menu · `order 1,3` frazy zamówienia · `tell 1` kontekst dania_",
    "sv": "\n_💡 #N = ursprungligt menynummer · `order 1,3` för beställningsfraser · `tell 1` för rättens bakgrund_",
    "da": "\n_💡 #N = oprindeligt menunummer · `order 1,3` for bestillingsfraser · `tell 1` for rettens baggrund_",
    "no": "\n_💡 #N = opprinnelig menynummer · `order 1,3` for bestillingsfraser · `tell 1` for rettens bakgrunn_",
    "fi": "\n_💡 #N = alkuperäinen menunumero · `order 1,3` tilauslauseet · `tell 1` annoksen tausta_",
    "cs": "\n_💡 #N = původní číslo v menu · `order 1,3` fráze pro objednání · `tell 1` kontext pokrmu_",
    "hu": "\n_💡 #N = eredeti menüszám · `order 1,3` rendelési kifejezések · `tell 1` étel háttér_",
    "el": "\n_💡 #N = αρχικός αριθμός μενού · `order 1,3` φράσεις παραγγελίας · `tell 1` ιστορικό πιάτου_",
    "tr": "\n_💡 #N = orijinal menü numarası · `order 1,3` sipariş ifadeleri · `tell 1` yemek bilgisi_",
    "uk": "\n_💡 #N = оригінальний номер меню · `order 1,3` фрази замовлення · `tell 1` контекст страви_",
    "ar": "\n_💡 #N = الرقم الأصلي في القائمة · `order 1,3` لعبارات الطلب · `tell 1` لخلفية الطبق_",
    "he": "\n_💡 #N = מספר תפריט מקורי · `order 1,3` לביטויי הזמנה · `tell 1` לרקע המנה_",
    "hi": "\n_💡 #N = मेनू का मूल नंबर · ऑर्डर वाक्यांश के लिए `order 1,3` · व्यंजन की पृष्ठभूमि के लिए `tell 1`_",
    "vi": "\n_💡 #N = số gốc trên thực đơn · `order 1,3` câu gọi món · `tell 1` thông tin món_",
    "th": "\n_💡 #N = หมายเลขเดิมในเมนู · `order 1,3` วลีสั่งอาหาร · `tell 1` ข้อมูลเมนู_",
    "id": "\n_💡 #N = nomor asli menu · Kirim `order 1,3` untuk frasa pemesanan · `tell 1` untuk info menu_",
    "ms": "\n_💡 #N = nombor asal menu · Hantar `order 1,3` untuk frasa pesanan · `tell 1` untuk info menu_",
    "tl": "\n_💡 #N = orihinal na numero ng menu · `order 1,3` para sa pang-order na pananalita · `tell 1` para sa background ng ulam_",
},
```

### A.7 `risk_summary_label`

```python
"risk_summary_label": {
    "en": "Risk Summary",
    "zh": "风险总览",
    "zh-tw": "風險總覽",
    "ja": "リスク概要",
    "ko": "위험 요약",
    "es": "Resumen de Riesgos",
    "de": "Risikoübersicht",
    "fr": "Résumé des Risques",
    "ru": "Сводка рисков",
    "it": "Riepilogo Rischi",
    "pt": "Resumo de Riscos",
    "nl": "Risico-overzicht",
    "pl": "Podsumowanie Ryzyka",
    "sv": "Risköversikt",
    "da": "Risikooversigt",
    "no": "Risikooversikt",
    "fi": "Riskien yhteenveto",
    "cs": "Přehled rizik",
    "hu": "Kockázati Összefoglaló",
    "el": "Σύνοψη Κινδύνων",
    "tr": "Risk Özeti",
    "uk": "Огляд ризиків",
    "ar": "ملخص المخاطر",
    "he": "סיכום סיכונים",
    "hi": "जोखिम सारांश",
    "vi": "Tóm Tắt Rủi Ro",
    "th": "สรุปความเสี่ยง",
    "id": "Ringkasan Risiko",
    "ms": "Ringkasan Risiko",
    "tl": "Buod ng Panganib",
},
```

### A.8 `top3_label`

```python
"top3_label": {
    "en": "TOP 3 Recommended",
    "zh": "TOP 3 推荐",
    "zh-tw": "TOP 3 推薦",
    "ja": "おすすめ TOP 3",
    "ko": "TOP 3 추천",
    "es": "TOP 3 Recomendados",
    "de": "TOP 3 Empfehlungen",
    "fr": "TOP 3 Recommandés",
    "ru": "ТОП 3 рекомендации",
    "it": "TOP 3 Consigliati",
    "pt": "TOP 3 Recomendados",
    "nl": "TOP 3 Aanbevolen",
    "pl": "TOP 3 Polecane",
    "sv": "TOP 3 Rekommenderade",
    "da": "TOP 3 Anbefalede",
    "no": "TOP 3 Anbefalte",
    "fi": "TOP 3 Suositukset",
    "cs": "TOP 3 Doporučené",
    "hu": "TOP 3 Ajánlott",
    "el": "TOP 3 Προτεινόμενα",
    "tr": "TOP 3 Öneri",
    "uk": "ТОП 3 рекомендації",
    "ar": "أفضل 3 توصيات",
    "he": "TOP 3 מומלצים",
    "hi": "TOP 3 अनुशंसित",
    "vi": "TOP 3 Đề Xuất",
    "th": "TOP 3 แนะนำ",
    "id": "TOP 3 Rekomendasi",
    "ms": "TOP 3 Cadangan",
    "tl": "TOP 3 Inirerekomenda",
},
```

---

## 附录 B：Dish lore Gemini prompt 完整模板（用于 dish_lore.py）

见 §3.2 中 `_PROMPT_TEMPLATE` 字符串字面量。注意：

- 输入 `original_name` 和 `translated_name` 是双语锚点
- 输出语言由 `user_lang` 控制（30 种语言之一）
- `temperature=0.6` 比菜单分析的 0.3 高，因为文化叙事需要更丰富的语言变化
- 单次调用、单次响应，不走 schema（lore 是自由叙事，schema 反而限制表达力）

---

## 附录 C：menu_context dict 字段约定

```python
# main.py 中存入 menu_context 的元素结构
{
    "seq": int,                   # 1, 2, 3...（用户 order N / tell N 引用的编号）
    "original_number": str | None,  # 菜单原编号 "5" / "A12" / None
    "original_name": str,           # 原文菜名，必填，order/tell 都用它
    "translated_name": str,         # 译文菜名，tell 提示文案用
    "safety": str,                  # "safe" / "caution" / "unsafe"
}
```

> 不存价格、attributes、emoji 等冗余字段——这些已经渲染到用户的报告里，30 分钟内不会再次需要。

---

## 附录 D：实现核对清单

- [ ] Step 1 · 8 个 i18n key × 30 语言（附录 A 复制）
- [ ] Step 2 · Pydantic schema + renderer.py + 单元测试
- [ ] Step 3 · ai_engine 接 response_schema + prompt 重写
- [ ] Step 4 · menu_service + main.py order 适配
- [ ] Step 5 · main.py onboarding 分支
- [ ] Step 6 · dish_lore.py + tell N
- [ ] Step 7 · 3 张真实菜单图端到端回归
