# Onboarding Tips & Menu Schema Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现 spec `docs/02-design/features/onboarding-tips-and-menu-schema.design.md` 中的 4 个 UX 改动：新用户拍摄 tips、菜单输出 schema 化、三档安全图标 + 英文属性标签、`tell N` 菜品背景命令。

**Architecture:** Schema-first Gemini 调用（Pydantic + `response_schema`）+ 后端 `renderer.py` 渲染 WhatsApp markdown + `menu_context` 从 `list[str]` 升级为 `list[dict]`；新模块 `dish_lore.py` 处理 `tell N` 命令的全维度菜品背景；onboarding 在 `main.py` 内区分新老用户分支。

**Tech Stack:** Python 3.11+，FastAPI，Pydantic v2，google-genai（async），Twilio，pytest

**Spec 引用约定：** 后文中 `Spec §X` 指代 spec 文档的第 X 节，`Spec Appendix A.N` 指代附录 A 的第 N 小节。

---

## Pre-flight Checks

- [ ] **P1：确认当前分支**

```bash
git branch --show-current
```

预期输出：`feat/synchronous-backgroundtasks`（或用户希望的实现分支；若不同请先与用户对齐）。

- [ ] **P2：依赖检查**

```bash
.venv/bin/pip show pydantic | grep Version
.venv/bin/pip show google-genai | grep Version
```

预期 `pydantic` ≥ 2.0；`google-genai` 已安装。若缺：

```bash
uv pip install -e ".[dev]"
```

- [ ] **P3：测试基线**

```bash
.venv/bin/pytest verify_bot.py -v --tb=short
```

预期：所有测试通过（绿色基线）。

- [ ] **P4：读 spec**

打开 `docs/02-design/features/onboarding-tips-and-menu-schema.design.md`，至少通读 §1–§5、§9 与附录 A。

> **本项目规则**（来自 `CLAUDE.md`）：
> 1. **一文件一提交**：严禁将多个文件的修改打包在一个 Commit 中。每个 Task 内的 test 文件提交和实现文件提交分两次进行。
> 2. **commit message 中英双语**，英文块在前，中文在后；conventional commits 格式（`feat:` / `fix:` / `docs:` / `refactor:` / `test:`）。
> 3. **不要 `git add .`**，每次明确指定文件名。
> 4. **包管理用 `uv pip install`**，不用 pip。

---

## Task 1: 新增 8 个 i18n key × 30 语言

**Files:**
- Modify: `verify_bot.py`（新增参数化测试）
- Modify: `i18n.py`（在 `_TEMPLATES` dict 中追加 8 个 key）

**Spec 引用：** §1.2、§2.7、§3.4、Appendix A.1–A.8

---

- [ ] **Step 1.1：在 verify_bot.py 末尾新增 i18n 完整性测试**

在 `verify_bot.py` 文件末尾（最后一个测试函数之后）追加：

```python
# ========== i18n 新增 key 完整性 ==========

_NEW_I18N_KEYS = [
    "photo_tips_full",
    "photo_tips_short",
    "generating_lore",
    "tell_invalid",
    "tell_no_menu_or_invalid",
    "dish_list_legend",
    "risk_summary_label",
    "top3_label",
]

_SUPPORTED_LANGS = [
    "en", "zh", "zh-tw", "ja", "ko",
    "es", "de", "fr", "ru", "it", "pt", "nl", "pl", "sv", "da", "no", "fi", "cs", "hu",
    "el", "tr", "uk", "ar", "he",
    "hi", "vi", "th", "id", "ms", "tl",
]


@pytest.mark.parametrize("key", _NEW_I18N_KEYS)
@pytest.mark.parametrize("lang", _SUPPORTED_LANGS)
def test_new_i18n_key_resolves_per_lang(key, lang):
    """每个新增 key 在每种支持语言下都必须返回非空字符串，
    且不能 fallback 到 'missing template' 标记。"""
    from i18n import t
    # 注入占位符让带 {dish} / {max_index} 的模板不抛 KeyError
    text = t(key, lang, dish="TEST_DISH", max_index=5)
    assert text, f"empty text for key={key} lang={lang}"
    assert "missing template" not in text, f"missing key={key} lang={lang}"


def test_dish_list_legend_contains_command_hints():
    """报告末尾说明必须提及 order 和 tell 两种命令，便于用户发现功能。"""
    from i18n import t
    en = t("dish_list_legend", "en")
    zh = t("dish_list_legend", "zh")
    assert "order" in en and "tell" in en
    assert "order" in zh and "tell" in zh


def test_photo_tips_full_mentions_key_concepts():
    """详细 tips 至少包含 4 个核心关键词（整页 / 多页 / 光线 / 反光）的一种翻译变体。"""
    from i18n import t
    zh = t("photo_tips_full", "zh")
    assert "整页" in zh
    assert "多页" in zh or "多张" in zh
    assert "光" in zh
    assert "反光" in zh
```

- [ ] **Step 1.2：跑测试验证失败**

```bash
.venv/bin/pytest verify_bot.py::test_new_i18n_key_resolves_per_lang -v --tb=short 2>&1 | head -40
```

预期：240 个参数化用例失败，错误信息含 `missing template: photo_tips_full` 等。

- [ ] **Step 1.3：提交测试文件**

```bash
git add verify_bot.py
git commit -m "$(cat <<'EOF'
test(i18n): assert 8 new keys resolve in all 30 languages

Adds parametrized assertions for photo_tips_full / photo_tips_short /
generating_lore / tell_invalid / tell_no_menu_or_invalid / dish_list_legend /
risk_summary_label / top3_label across all 30 supported language codes.

新增 8 个 i18n key × 30 语言 = 240 条参数化断言，
覆盖 photo_tips_full / photo_tips_short / generating_lore /
tell_invalid / tell_no_menu_or_invalid / dish_list_legend /
risk_summary_label / top3_label 在所有 30 种支持语言下的解析。

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

- [ ] **Step 1.4：在 i18n.py 中追加 8 个新 key 的 30 语言 dict**

打开 `i18n.py`，定位到 `_TEMPLATES` dict 最后一个 entry（当前为 `help_hint` 紧贴 `}` 闭合）的前一个逗号后插入。

**从 spec 附录 A 直接复制粘贴**：

- A.1 `photo_tips_full`（spec line 530-565）→ 复制整段 dict 字面量
- A.2 `photo_tips_short`（line 567-602）
- A.3 `generating_lore`（line 604-639）
- A.4 `tell_invalid`（line 641-676）
- A.5 `tell_no_menu_or_invalid`（line 678-713）
- A.6 `dish_list_legend`（line 715-750）
- A.7 `risk_summary_label`（line 754-786）
- A.8 `top3_label`（line 790-822）

**插入位置示例**（i18n.py 修改前后对比）：

修改前（i18n.py 末尾片段）：
```python
    "help_hint": {
        "en": "\n_💡 Send `help` for full reference_",
        # ... 其余 29 种语言
        "tl": "\n_💡 Magpadala ng `help` para sa buong gabay_",
    },
}

_FALLBACK_LANG = "en"
```

修改后：
```python
    "help_hint": {
        "en": "\n_💡 Send `help` for full reference_",
        # ... 其余 29 种语言
        "tl": "\n_💡 Magpadala ng `help` para sa buong gabay_",
    },

    "photo_tips_full": {
        "en": "\n\n📷 *Photo Tips for Best Results*\n- Capture the *full page*, not just one corner\n- For multi-page menus, send *each page separately*\n- Ensure *good lighting* and clear text\n- Hold the camera *straight* on the menu\n- *Avoid glare* on laminated menus (tilt slightly)\n- Don't let fingers / dishes / shadows cover dish names",
        # ... 完整复制 spec Appendix A.1 中的 30 条
    },

    "photo_tips_short": {
        # ... 完整复制 spec Appendix A.2
    },

    "generating_lore": {
        # ... A.3
    },

    "tell_invalid": {
        # ... A.4
    },

    "tell_no_menu_or_invalid": {
        # ... A.5
    },

    "dish_list_legend": {
        # ... A.6
    },

    "risk_summary_label": {
        # ... A.7
    },

    "top3_label": {
        # ... A.8
    },
}

_FALLBACK_LANG = "en"
```

> ⚠️ 重要：复制时保留所有占位符 `{dish}`、`{max_index}`，保留所有 emoji（`📷`、`💡` 等），保留 WhatsApp 格式标记 `*bold*` / `_italic_` / `` `code` ``。

- [ ] **Step 1.5：跑测试验证通过**

```bash
.venv/bin/pytest verify_bot.py::test_new_i18n_key_resolves_per_lang -v --tb=short 2>&1 | tail -10
.venv/bin/pytest verify_bot.py::test_dish_list_legend_contains_command_hints verify_bot.py::test_photo_tips_full_mentions_key_concepts -v
```

预期：全部 242 个用例通过（240 参数化 + 2 内容校验）。

跑一次全量回归确保没破坏既有测试：

```bash
.venv/bin/pytest verify_bot.py -v --tb=short 2>&1 | tail -20
```

预期：全部通过。

- [ ] **Step 1.6：提交 i18n.py**

```bash
git add i18n.py
git commit -m "$(cat <<'EOF'
feat(i18n): add 8 keys for onboarding tips + tell N + schema labels

- photo_tips_full / photo_tips_short: new-user / returning-user photo guidance
- generating_lore: tell N acknowledgement
- tell_invalid / tell_no_menu_or_invalid: tell N error paths
- dish_list_legend: footer explaining #N vs order N vs tell N
- risk_summary_label / top3_label: schema-rendered report headers

All 8 keys ship full coverage for the 30 supported language codes (240 entries).

新增 8 个 i18n key 完整 30 语言覆盖：
- photo_tips_full / photo_tips_short：新老用户拍摄引导
- generating_lore：tell N 触发确认
- tell_invalid / tell_no_menu_or_invalid：tell N 错误路径
- dish_list_legend：报告末尾解释 #N / order N / tell N 三套语义
- risk_summary_label / top3_label：schema 渲染区块标题

共 240 条文案。

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 2: Pydantic schema for menu output

**Files:**
- Modify: `verify_bot.py`（新增 schema 单元测试）
- Modify: `ai_engine.py`（在文件头部插入 Pydantic 模型）

**Spec 引用：** §2.1

---

- [ ] **Step 2.1：在 verify_bot.py 中新增 schema 测试**

在 verify_bot.py 文件末尾追加：

```python
# ========== Pydantic schema 单元测试 ==========

def test_dish_schema_minimum_fields():
    """Dish 模型最小字段集：seq + original_name + translated_name + safety 必填，
    其余字段都有合理默认值。"""
    from ai_engine import Dish, DishSafety
    d = Dish(
        seq=1,
        original_name="Nasi Goreng",
        translated_name="印尼炒饭",
        safety=DishSafety.SAFE,
    )
    assert d.original_number is None
    assert d.safety_reason is None
    assert d.attributes == []
    assert d.allergen_emojis == ""
    assert d.spice_level == 0
    assert d.price_original is None
    assert d.price_converted is None
    assert d.is_top_pick is False


def test_dish_schema_spice_level_bounds():
    """spice_level 必须在 0-3 之间。"""
    from ai_engine import Dish, DishSafety
    from pydantic import ValidationError

    Dish(seq=1, original_name="A", translated_name="A", safety=DishSafety.SAFE, spice_level=0)
    Dish(seq=1, original_name="A", translated_name="A", safety=DishSafety.SAFE, spice_level=3)
    with pytest.raises(ValidationError):
        Dish(seq=1, original_name="A", translated_name="A", safety=DishSafety.SAFE, spice_level=4)
    with pytest.raises(ValidationError):
        Dish(seq=1, original_name="A", translated_name="A", safety=DishSafety.SAFE, spice_level=-1)


def test_menu_report_with_top3_reasons():
    """MenuReport 的 top3_reasons 是 list[TopPickReason]，每项有 seq + reason。"""
    from ai_engine import Dish, DishSafety, MenuReport, TopPickReason
    r = MenuReport(
        risk_summary="一切安全",
        dishes=[
            Dish(seq=1, original_name="A", translated_name="甲", safety=DishSafety.SAFE),
        ],
        top3_reasons=[TopPickReason(seq=1, reason="经典首选")],
    )
    assert r.dishes[0].seq == 1
    assert r.top3_reasons[0].reason == "经典首选"
    assert r.cultural_note is None


def test_dish_attribute_enum_values():
    """DishAttribute 枚举字符串值必须与 spec 一致，渲染时直接拼到 [Vegan][Halal] 中。"""
    from ai_engine import DishAttribute
    assert DishAttribute.VEGAN.value == "Vegan"
    assert DishAttribute.HALAL.value == "Halal"
    assert DishAttribute.GLUTEN_FREE.value == "GF"
    assert DishAttribute.DAIRY_FREE.value == "DF"
    assert DishAttribute.NUT_FREE.value == "NF"
    assert DishAttribute.KOSHER.value == "Kosher"
    assert DishAttribute.VEGETARIAN.value == "Vegetarian"
```

- [ ] **Step 2.2：跑测试验证失败**

```bash
.venv/bin/pytest verify_bot.py::test_dish_schema_minimum_fields -v 2>&1 | tail -15
```

预期：`ImportError` 或 `AttributeError`，因为 `ai_engine.Dish` 还不存在。

- [ ] **Step 2.3：提交测试文件**

```bash
git add verify_bot.py
git commit -m "$(cat <<'EOF'
test(ai_engine): cover Dish / MenuReport / DishAttribute schema contracts

- Minimum required fields and optional defaults for Dish
- spice_level bounds enforcement (0-3)
- MenuReport with TopPickReason wrapping
- DishAttribute enum string values used by [Vegan] etc. labels

为 ai_engine 即将引入的 Pydantic schema 补足约束契约测试：
- Dish 最小必填字段 + 可选字段默认值
- spice_level 边界 (0-3) 强制
- MenuReport 与 TopPickReason 嵌套
- DishAttribute 字符串值（决定 [Vegan][Halal][GF] 渲染）

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

- [ ] **Step 2.4：在 ai_engine.py 头部插入 Pydantic 模型**

打开 `ai_engine.py`，在现有 `import` 块之后、`_build_http_options()` 之前，插入：

```python
from enum import Enum

from pydantic import BaseModel, Field


class DishSafety(str, Enum):
    SAFE = "safe"
    CAUTION = "caution"
    UNSAFE = "unsafe"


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
    original_number: str | None = Field(
        default=None,
        description="Number printed on the menu, e.g. '5' or 'A12'. Omit if menu has no numbering for this dish."
    )
    original_name: str = Field(description="Dish name in original language, always preserved")
    translated_name: str = Field(description="Translated dish name in target language")
    safety: DishSafety
    safety_reason: str | None = Field(
        default=None,
        description="If caution/unsafe, the offending or potentially offending ingredient(s)"
    )
    attributes: list[DishAttribute] = Field(default_factory=list)
    allergen_emojis: str = Field(
        default="",
        description="Concatenated allergen emojis: 🥜🦐🥛🌾🐟🥚🦀 (repeat for emphasis)"
    )
    spice_level: int = Field(default=0, ge=0, le=3, description="0 none, 1 mild, 2 medium, 3 hot")
    price_original: str | None = Field(default=None, description="e.g. '50K IDR'")
    price_converted: str | None = Field(
        default=None,
        description="e.g. '23 CNY', shown only when home currency != IDR"
    )
    is_top_pick: bool = False


class TopPickReason(BaseModel):
    seq: int = Field(description="Refers to Dish.seq in the same MenuReport")
    reason: str = Field(description="One-line reason why this dish is recommended")


class MenuReport(BaseModel):
    risk_summary: str = Field(description="One-line risk overview for the user's allergens")
    dishes: list[Dish]
    top3_reasons: list[TopPickReason] = Field(default_factory=list)
    cultural_note: str | None = Field(
        default=None,
        description="Optional one-line cultural context for the whole menu"
    )
```

- [ ] **Step 2.5：跑测试验证通过**

```bash
.venv/bin/pytest verify_bot.py::test_dish_schema_minimum_fields verify_bot.py::test_dish_schema_spice_level_bounds verify_bot.py::test_menu_report_with_top3_reasons verify_bot.py::test_dish_attribute_enum_values -v
```

预期：4 个用例通过。

- [ ] **Step 2.6：提交 ai_engine.py**

```bash
git add ai_engine.py
git commit -m "$(cat <<'EOF'
feat(ai_engine): introduce Pydantic schema for structured menu output

- DishSafety enum: safe / caution / unsafe (rendered later as ✅ / ⚠️ / ❌)
- DishAttribute enum: Vegan / Vegetarian / Halal / Kosher / GF / DF / NF
- Dish: seq + original_number + original_name + translated_name + safety + reasons + attributes + emojis + spice + price + is_top_pick
- TopPickReason: seq -> reason mapping for the TOP 3 section
- MenuReport: risk_summary + dishes + top3_reasons + cultural_note

This schema is wired into Gemini's response_schema in a subsequent task.

为菜单结构化输出引入 Pydantic schema（后续任务会接入 Gemini response_schema）：
- DishSafety / DishAttribute 枚举（渲染时映射到 emoji 与方括号标签）
- Dish 完整字段集（编号 / 双语菜名 / 安全 / 属性 / emoji / 辣度 / 价格 / 推荐）
- TopPickReason 关联 seq 与推荐理由
- MenuReport 顶层结构含风险总览与文化注

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 3: 新建 renderer.py 模块

**Files:**
- Modify: `verify_bot.py`（新增 renderer 单元测试）
- Create: `renderer.py`（菜单 markdown 渲染）

**Spec 引用：** §2.3、§2.4、§4

---

- [ ] **Step 3.1：在 verify_bot.py 中新增 renderer 测试**

末尾追加：

```python
# ========== renderer.py 单元测试 ==========

def _sample_menu_report():
    """构造覆盖 safe/caution/unsafe + 编号/无编号 + 辣度/top_pick + 价格的样本。"""
    from ai_engine import Dish, DishSafety, DishAttribute, MenuReport, TopPickReason
    return MenuReport(
        risk_summary="2 dishes contain peanuts.",
        dishes=[
            Dish(
                seq=1,
                original_number="5",
                original_name="Gado-Gado",
                translated_name="印尼蔬菜沙拉",
                safety=DishSafety.SAFE,
                attributes=[DishAttribute.VEGAN, DishAttribute.GLUTEN_FREE],
                allergen_emojis="🥜",
                price_original="50K IDR",
                price_converted="23 CNY",
                is_top_pick=True,
            ),
            Dish(
                seq=2,
                original_number="7",
                original_name="Sate Babi",
                translated_name="猪肉沙嗲",
                safety=DishSafety.UNSAFE,
                safety_reason="含花生酱",
                attributes=[DishAttribute.DAIRY_FREE],
                allergen_emojis="🥜🥜",
                price_original="45K IDR",
                price_converted="21 CNY",
            ),
            Dish(
                seq=3,
                original_name="Ikan Bakar",
                translated_name="烤鱼",
                safety=DishSafety.CAUTION,
                safety_reason="可能含虾酱",
                attributes=[DishAttribute.HALAL, DishAttribute.GLUTEN_FREE],
                spice_level=2,
                price_original="80K IDR",
            ),
        ],
        top3_reasons=[
            TopPickReason(seq=1, reason="唯一对花生过敏者也安全的素食选项"),
        ],
        cultural_note="椰风海韵的标准印尼套餐组合",
    )


def test_renderer_safety_icons():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    # safe / unsafe / caution 三档图标都应出现
    assert "✅" in text
    assert "❌" in text
    assert "⚠️" in text


def test_renderer_preserves_original_dish_name():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "*Gado-Gado*" in text
    assert "*Sate Babi*" in text
    assert "*Ikan Bakar*" in text


def test_renderer_emits_hash_number_for_numbered_dishes():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "#5" in text
    assert "#7" in text
    # 第 3 道无 original_number，不应出现 #None / #
    assert "#None" not in text


def test_renderer_emits_attribute_labels():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "[Vegan]" in text
    assert "[GF]" in text
    assert "[Halal]" in text
    assert "[DF]" in text


def test_renderer_emits_spice_emojis():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "🌶️🌶️" in text
    # 第 1 道 spice_level=0，不应有辣椒
    line1 = [ln for ln in text.split("\n") if ln.startswith("1.")][0]
    assert "🌶️" not in line1


def test_renderer_emits_top_pick_star():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    line1 = [ln for ln in text.split("\n") if ln.startswith("1.")][0]
    assert "🌟" in line1


def test_renderer_emits_price_with_conversion():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "50K IDR" in text
    assert "23 CNY" in text


def test_renderer_emits_top3_block_with_reason():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "TOP 3" in text
    assert "Gado-Gado" in text  # top pick 名字应出现在 top3 区块
    assert "唯一对花生过敏者也安全的素食选项" in text


def test_renderer_emits_legend_and_disclaimer():
    from renderer import render_menu_report
    text = render_menu_report(_sample_menu_report(), "zh")
    assert "#N" in text  # legend 提示 #N 含义
    assert "order" in text and "tell" in text  # legend 提到两种命令
```

- [ ] **Step 3.2：跑测试验证失败**

```bash
.venv/bin/pytest verify_bot.py -k "renderer" -v --tb=short 2>&1 | tail -20
```

预期：所有 9 个 renderer 测试因 `ModuleNotFoundError: No module named 'renderer'` 失败。

- [ ] **Step 3.3：提交测试文件**

```bash
git add verify_bot.py
git commit -m "$(cat <<'EOF'
test(renderer): assert WhatsApp markdown contract for MenuReport rendering

Nine fresh tests pin the exact output behavior of the upcoming renderer:
- safety icons (✅ / ❌ / ⚠️) for safe / unsafe / caution
- preserved original dish names (bold, untranslated)
- #N anchor only when original_number is set
- [Vegan] [GF] [Halal] etc. attribute labels
- 🌶️ spice emojis by level
- 🌟 top pick star
- price + currency conversion
- TOP 3 block citing reason
- footer legend + disclaimer linkage

为即将新建的 renderer.py 钉死 9 个输出契约：
安全图标、原文菜名加粗、原编号 #N、属性方括号标签、
辣度 emoji、推荐星、价格换算、TOP 3 区块、末尾说明。

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

- [ ] **Step 3.4：创建 renderer.py**

创建 `renderer.py`：

```python
"""把 ai_engine.MenuReport 渲染成 WhatsApp 友好的 markdown 文本。

WhatsApp 仅支持 *bold*、_italic_、`code`、~strike~ 四种 markdown，
不支持 # 标题。所有「区块标题」用 *bold* 模拟。
"""
from __future__ import annotations

from ai_engine import Dish, DishSafety, MenuReport
from i18n import t

_SAFETY_ICON = {
    DishSafety.SAFE: "✅",
    DishSafety.CAUTION: "⚠️",
    DishSafety.UNSAFE: "❌",
}


def render_menu_report(report: MenuReport, lang: str) -> str:
    """构造一段 WhatsApp 文本。结构：
    1. 顶部风险总览
    2. 菜品列表（每道 1-2 行）
    3. TOP 3 推荐区块（如存在）
    4. 文化注（如存在）
    5. legend + disclaimer
    """
    lines: list[str] = []

    lines.append(f"*⚠️ {t('risk_summary_label', lang)}*")
    lines.append(report.risk_summary)
    lines.append("")

    for dish in report.dishes:
        lines.append(_render_dish_line(dish))
        price_line = _render_price_line(dish)
        if price_line:
            lines.append(price_line)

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
    parts: list[str] = [f"{dish.seq}.", _SAFETY_ICON[dish.safety]]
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


def _render_price_line(dish: Dish) -> str:
    if not dish.price_original:
        return ""
    price = dish.price_original
    if dish.price_converted:
        price = f"{price} (≈ {dish.price_converted})"
    return f"   _{price}_"
```

- [ ] **Step 3.5：跑测试验证通过**

```bash
.venv/bin/pytest verify_bot.py -k "renderer" -v --tb=short 2>&1 | tail -20
```

预期：9 个 renderer 测试全部通过。

- [ ] **Step 3.6：提交 renderer.py**

```bash
git add renderer.py
git commit -m "$(cat <<'EOF'
feat(renderer): new module to render MenuReport into WhatsApp markdown

render_menu_report() returns a WhatsApp-formatted string from a
Pydantic MenuReport. Layout:

1. *⚠️ Risk Summary* header + one-line summary
2. Per-dish line: {seq}. {safety_icon} *#N* *original* / translated
   — reason [Vegan][GF] 🥜🥜 🌶️🌶️ 🌟
   indented price line below (when present)
3. *🏆 TOP 3* block, each entry "seq. translated_name — reason"
4. Optional one-line cultural note (italic)
5. Footer legend (key i18n: dish_list_legend) + disclaimer

新建 renderer 模块，将 Pydantic MenuReport 渲染为 WhatsApp markdown：
顶部风险总览 → 每道菜一行（含编号 / 原文 / 译文 / 安全标 / 属性 / emoji / 价格）
→ TOP 3 推荐区块 → 文化注 → 末尾命令说明 + 免责声明。

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 4: ai_engine 接入 response_schema + prompt 重写

**Files:**
- Modify: `verify_bot.py`（新增 mock Gemini 集成测试）
- Modify: `ai_engine.py`（改造 `analyze_menu_with_allergens` + 重写 system prompt）

**Spec 引用：** §2.2

---

- [ ] **Step 4.1：在 verify_bot.py 中新增 ai_engine 集成测试**

末尾追加：

```python
# ========== ai_engine response_schema 集成 ==========

@pytest.mark.asyncio
async def test_analyze_menu_returns_menu_report_on_valid_json(monkeypatch):
    """Gemini 返回符合 schema 的 JSON 时，函数返回 MenuReport 对象（不是 str）。"""
    import ai_engine
    valid_json = """
    {
      "risk_summary": "2 dishes contain peanuts.",
      "dishes": [
        {
          "seq": 1,
          "original_number": "5",
          "original_name": "Gado-Gado",
          "translated_name": "印尼蔬菜沙拉",
          "safety": "safe",
          "attributes": ["Vegan", "GF"],
          "allergen_emojis": "🥜",
          "is_top_pick": true
        }
      ],
      "top3_reasons": [{"seq": 1, "reason": "经典素食"}]
    }
    """

    fake_response = MagicMock()
    fake_response.text = valid_json
    fake_response.candidates = []

    async def fake_generate(*_args, **_kwargs):
        return fake_response

    monkeypatch.setattr(ai_engine._client.aio.models, "generate_content", fake_generate)
    monkeypatch.setattr(ai_engine, "_compress_image", lambda b: b)

    result = await ai_engine.analyze_menu_with_allergens(
        image_bytes=b"fakeimg",
        allergens="peanut",
        target_lang="zh",
    )
    assert isinstance(result, ai_engine.MenuReport)
    assert result.dishes[0].original_name == "Gado-Gado"
    assert result.dishes[0].safety == ai_engine.DishSafety.SAFE


@pytest.mark.asyncio
async def test_analyze_menu_returns_friendly_string_on_api_error(monkeypatch):
    """Gemini 抛 APIError (429) 时，返回面向用户的 str 提示而非异常。"""
    import ai_engine
    from google.genai import errors as genai_errors

    async def fake_generate(*_args, **_kwargs):
        raise genai_errors.APIError(429, {"error": {"message": "rate limit"}}, response_json={})

    monkeypatch.setattr(ai_engine._client.aio.models, "generate_content", fake_generate)
    monkeypatch.setattr(ai_engine, "_compress_image", lambda b: b)

    result = await ai_engine.analyze_menu_with_allergens(
        image_bytes=b"x", allergens="", target_lang="en",
    )
    assert isinstance(result, str)
    assert "繁忙" in result or "busy" in result.lower() or "1 分钟" in result


@pytest.mark.asyncio
async def test_analyze_menu_returns_friendly_string_on_malformed_json(monkeypatch):
    """Gemini 返回的 JSON 不符合 schema 时，返回 friendly str（不抛异常）。"""
    import ai_engine

    fake_response = MagicMock()
    fake_response.text = "{not valid json at all}"
    fake_response.candidates = []

    async def fake_generate(*_args, **_kwargs):
        return fake_response

    monkeypatch.setattr(ai_engine._client.aio.models, "generate_content", fake_generate)
    monkeypatch.setattr(ai_engine, "_compress_image", lambda b: b)

    result = await ai_engine.analyze_menu_with_allergens(
        image_bytes=b"x", allergens="", target_lang="zh",
    )
    assert isinstance(result, str)
    assert "⚠️" in result
```

注意：本套测试需要 `pytest-asyncio` 插件。检查 `pyproject.toml [tool.pytest.ini_options]` 或 `[project.optional-dependencies] dev`：

```bash
grep -E "asyncio|pytest" pyproject.toml
```

若未安装，先：

```bash
uv pip install pytest-asyncio
```

并确认 `pyproject.toml` 中有 `asyncio_mode = "auto"` 或测试用 `@pytest.mark.asyncio` 装饰器（我们已用后者）。

- [ ] **Step 4.2：跑测试验证失败**

```bash
.venv/bin/pytest verify_bot.py::test_analyze_menu_returns_menu_report_on_valid_json -v --tb=short 2>&1 | tail -20
```

预期：`AssertionError` 因为当前 `analyze_menu_with_allergens` 返回 str 而非 MenuReport。

- [ ] **Step 4.3：提交测试文件**

```bash
git add verify_bot.py
git commit -m "$(cat <<'EOF'
test(ai_engine): cover schema parse, API error, and malformed JSON paths

- Valid schema-conformant JSON -> MenuReport object
- APIError 429 -> friendly Chinese/English string (no exception)
- Malformed JSON -> friendly string with ⚠️ prefix (no exception)

为 ai_engine schema 化改造钉死 3 条路径：
- 合法 JSON 解析为 MenuReport
- Gemini 限流 429 转用户友好提示
- JSON 格式错误转用户友好提示（不抛异常）

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

- [ ] **Step 4.4：改写 ai_engine.py 的 `_build_system_prompt` 与 `analyze_menu_with_allergens`**

替换整个 `_build_system_prompt` 函数：

```python
def _build_system_prompt(
    allergens: str,
    target_lang: str,
    home_currency: str | None = None,
    exchange_rate: float | None = None,
    grounding_context: str | None = None,
) -> str:
    price_instruction = ""
    if home_currency and exchange_rate:
        price_instruction = (
            f"\nFor price_converted: convert any visible price to {home_currency} "
            f"using rate 1 IDR = {exchange_rate:.6f} {home_currency}. "
            f"Format as e.g. '23 {home_currency}'."
        )

    grounding_block = ""
    if grounding_context:
        grounding_block = (
            "\n\n=== VERIFIED RECIPE DATABASE (authoritative — use these facts) ===\n"
            f"{grounding_context}\n"
            "=== END DATABASE ===\n"
            "When a dish on the menu matches one in the database above, TRUST the database "
            "ingredients and allergen labels over your general knowledge.\n"
        )

    return (
        "Role: You are a world-class Michelin Chef and Clinical Dietitian specializing "
        "in international travel food safety, especially Southeast Asian cuisine.\n"
        f"{grounding_block}\n"
        "Task: Analyze the menu image and return a JSON object conforming to MenuReport schema.\n\n"
        "Per-dish field guidance:\n"
        f"- seq: sequential 1, 2, 3... in the order they appear on the menu\n"
        "- original_number: if the menu has a printed number/code for this dish "
        "(e.g. '5', 'A12', 'B-3'), include the number. Omit entirely if not numbered.\n"
        "- original_name: ALWAYS preserve the dish name in its original language. "
        "Do NOT translate this field.\n"
        f"- translated_name: translate the dish name into language code: {target_lang}.\n"
        f"- safety: classify against user's allergens [{allergens}]:\n"
        "    * 'safe' = no conflict\n"
        "    * 'caution' = MAY contain a hidden allergen (e.g. shrimp paste in Thai curry, "
        "hidden dairy, fish sauce, nut oils — not visible but typical for this cuisine)\n"
        "    * 'unsafe' = CONFIRMED contains a listed allergen\n"
        "- safety_reason: required when caution/unsafe. One short phrase like '含花生酱' "
        f"in {target_lang}. Empty/null when safe.\n"
        "- attributes: zero or more of Vegan / Vegetarian / Halal / Kosher / GF / DF / NF. "
        "Only include when clearly applicable from the dish composition.\n"
        "- allergen_emojis: concatenated emojis for triggered allergen categories. "
        "Use 🥜 (nuts), 🦐 (shellfish), 🥛 (dairy), 🌾 (gluten), 🐟 (fish), 🥚 (egg), 🦀 (crustacean). "
        "Repeat for emphasis (🥜🥜 = strong nut content).\n"
        "- spice_level: 0 (none) / 1 (mild) / 2 (medium) / 3 (hot). Inferred from "
        "cuisine norms even if menu doesn't say.\n"
        f"- price_original: as-is from menu when visible, e.g. '50K IDR'.\n"
        f"{price_instruction}\n"
        "- is_top_pick: true for the 3 dishes you would include in TOP 3 recommendations "
        "(safest + most tourist-friendly + reasonable price). Exactly 3 dishes should "
        "have is_top_pick=true.\n\n"
        "top3_reasons: list exactly 3 entries, each referencing one of the top_pick dishes "
        f"by seq, with a single-line reason in {target_lang}.\n\n"
        "risk_summary: one short sentence in target language summarizing total risk "
        f"(e.g. '今日检测到 2 道含花生、1 道含虾的菜品'). Use target_lang={target_lang}.\n\n"
        "cultural_note: optional one-line cultural framing of the entire menu in target language. "
        "Leave null when nothing notable.\n\n"
        "If the menu is too large, only analyze the top 10 dishes (cover the most prominent / "
        "most likely ordered)."
    )
```

替换整个 `analyze_menu_with_allergens` 函数：

```python
async def analyze_menu_with_allergens(
    image_bytes: bytes,
    allergens: str,
    target_lang: str = "zh",
    home_currency: str | None = None,
    exchange_rate: float | None = None,
    grounding_context: str | None = None,
) -> MenuReport | str:
    """分析菜单图片，返回结构化 MenuReport 对象。

    失败路径返回 str（面向用户的友好提示），调用方据 isinstance 区分。
    """
    try:
        compressed = _compress_image(image_bytes)
    except Exception:
        logger.exception("image preprocess failed")
        return "⚠️ 图片格式无法识别，请重新拍摄一张清晰的菜单照片。"

    try:
        response = await _client.aio.models.generate_content(
            model=settings.gemini_model,
            contents=[
                "请分析这份菜单图片。",
                types.Part.from_bytes(data=compressed, mime_type="image/jpeg"),
            ],
            config=types.GenerateContentConfig(
                system_instruction=_build_system_prompt(
                    allergens, target_lang, home_currency, exchange_rate, grounding_context,
                ),
                response_mime_type="application/json",
                response_schema=MenuReport,
                temperature=0.3,
            ),
        )
    except errors.APIError as e:
        logger.exception("gemini api error code=%s message=%s", getattr(e, "code", "?"), str(e))
        code = getattr(e, "code", None)
        if code == 429:
            return "⚠️ AI 服务当前繁忙，请 1 分钟后重试。"
        if code == 404:
            return "⚠️ AI 模型配置错误，请联系开发者。"
        if code == 400:
            return "⚠️ 图片无法识别，请确认菜单清晰可读。"
        return "⚠️ AI 解析失败，请稍后重试。"
    except Exception:
        logger.exception("gemini unexpected error")
        return "⚠️ AI 解析异常，请稍后重试。"

    text = response.text
    if not text:
        logger.warning("gemini returned empty text, candidates=%s", response.candidates)
        return "⚠️ AI 未能识别菜单内容，请换一张更清晰的照片。"

    try:
        return MenuReport.model_validate_json(text)
    except Exception:
        logger.exception("gemini returned malformed json: %s", text[:500])
        return "⚠️ AI 输出格式异常，请稍后重试。"
```

- [ ] **Step 4.5：跑测试验证通过**

```bash
.venv/bin/pytest verify_bot.py -k "analyze_menu" -v --tb=short 2>&1 | tail -20
```

预期：3 个 analyze_menu 测试通过。

跑一次全量回归：

```bash
.venv/bin/pytest verify_bot.py -v --tb=short 2>&1 | tail -10
```

⚠️ **此处可能有既有测试失败**：现有图片测试（如 `test_image_webhook_enqueues_job`）通过 mock `menu_service.analyze_and_reply` 工作，不直接触发 ai_engine，所以应该不受影响。但若有任何测试直接 mock 了 `ai_engine.analyze_menu_with_allergens` 期望它返回 str，需要在 Task 5 中调整 menu_service 时一起更新。

如全量回归通过则继续；如失败，记录失败的 test 名称，在 Task 5 中修复。

- [ ] **Step 4.6：提交 ai_engine.py**

```bash
git add ai_engine.py
git commit -m "$(cat <<'EOF'
feat(ai_engine): switch to Gemini response_schema, return MenuReport

- System prompt now describes each MenuReport field semantically
  instead of dictating WhatsApp formatting (formatting moves to renderer)
- GenerateContentConfig adds response_mime_type=application/json
  and response_schema=MenuReport
- Function signature returns MenuReport | str:
  * MenuReport on success
  * str on image preprocess error / API error / empty text / malformed JSON
- Malformed JSON now caught and converted to user-facing message,
  no exception escapes to caller

Gemini 输出从自由文本切换到 schema 化 JSON：
- system prompt 改为按 MenuReport 字段语义引导（格式逻辑移交 renderer）
- 调用配置加 response_schema=MenuReport
- 函数签名返回 MenuReport | str（成功为对象，失败为面向用户的字符串）
- JSON 格式异常被捕获并转换为友好提示，不向上抛异常

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 5: menu_service 接 renderer + menu_context dict 升级

**Files:**
- Modify: `verify_bot.py`（更新既有 menu_context 测试 + 新增 renderer 调用断言）
- Modify: `menu_service.py`（调 renderer、存 dict、删除 `extract_dish_names` 相关）

**Spec 引用：** §2.5、§5

---

- [ ] **Step 5.1：在 verify_bot.py 中新增/修改 menu_service 测试**

末尾追加：

```python
# ========== menu_service schema + dict 升级 ==========

@pytest.mark.asyncio
async def test_analyze_and_reply_uses_renderer_and_stores_dict_context(monkeypatch):
    """analyze_and_reply 收到 MenuReport 后：
    1) 调 renderer.render_menu_report 渲染
    2) on_dishes_extracted 收到 list[dict]，每个 dict 含 original_name 等字段
    """
    import ai_engine
    import menu_service
    from ai_engine import Dish, DishSafety, MenuReport

    fake_report = MenuReport(
        risk_summary="all good",
        dishes=[
            Dish(seq=1, original_number="5", original_name="Nasi Goreng",
                 translated_name="印尼炒饭", safety=DishSafety.SAFE),
            Dish(seq=2, original_name="Rendang", translated_name="仁当牛肉",
                 safety=DishSafety.CAUTION, safety_reason="可能含椰浆"),
        ],
    )

    async def fake_analyze(*_args, **_kwargs):
        return fake_report

    async def fake_download(*_args, **_kwargs):
        return b"img"

    sent_messages: list[str] = []

    async def fake_send(twilio, to, body):
        sent_messages.append(body)

    monkeypatch.setattr(menu_service, "analyze_menu_with_allergens", fake_analyze)
    monkeypatch.setattr(menu_service, "download_twilio_media", fake_download)
    monkeypatch.setattr(menu_service, "send_whatsapp", fake_send)

    captured_dishes: list[dict] = []

    async def capture_dishes(wid, dishes):
        captured_dishes.extend(dishes)

    await menu_service.analyze_and_reply(
        http=MagicMock(),
        twilio=MagicMock(),
        whatsapp_id="whatsapp:+123",
        media_url="http://example/img.jpg",
        allergens="peanut",
        target_lang="zh",
        home_currency="CNY",
        exchange_rate=0.0005,
        grounding=None,
        on_dishes_extracted=capture_dishes,
    )

    # 1) 发出的消息应来自 renderer，包含 *Nasi Goreng* 和 #5
    assert len(sent_messages) == 1
    assert "*Nasi Goreng*" in sent_messages[0]
    assert "#5" in sent_messages[0]

    # 2) menu_context 收到 list[dict]
    assert len(captured_dishes) == 2
    assert captured_dishes[0]["original_name"] == "Nasi Goreng"
    assert captured_dishes[0]["original_number"] == "5"
    assert captured_dishes[0]["translated_name"] == "印尼炒饭"
    assert captured_dishes[0]["safety"] == "safe"
    assert captured_dishes[1]["original_number"] is None
    assert captured_dishes[1]["safety"] == "caution"


@pytest.mark.asyncio
async def test_analyze_and_reply_forwards_friendly_string_on_engine_error(monkeypatch):
    """ai_engine 返回 str（错误路径）时，menu_service 直接发给用户，不调 renderer。"""
    import menu_service

    async def fake_analyze(*_args, **_kwargs):
        return "⚠️ AI 服务繁忙"

    async def fake_download(*_args, **_kwargs):
        return b"img"

    sent: list[str] = []

    async def fake_send(twilio, to, body):
        sent.append(body)

    monkeypatch.setattr(menu_service, "analyze_menu_with_allergens", fake_analyze)
    monkeypatch.setattr(menu_service, "download_twilio_media", fake_download)
    monkeypatch.setattr(menu_service, "send_whatsapp", fake_send)

    await menu_service.analyze_and_reply(
        http=MagicMock(), twilio=MagicMock(), whatsapp_id="whatsapp:+x",
        media_url="http://x", allergens="", target_lang="zh",
        home_currency="USD", exchange_rate=None, grounding=None,
    )
    assert sent == ["⚠️ AI 服务繁忙"]


def test_extract_dish_names_removed():
    """extract_dish_names 函数已被移除（schema 后不再需要正则）。"""
    import menu_service
    assert not hasattr(menu_service, "extract_dish_names")
```

修改既有测试 `test_order_with_menu_context_enqueues_phrase`（约 verify_bot.py:547）：

**修改前**：
```python
def test_order_with_menu_context_enqueues_phrase(client):
    ...
    c.app.state.menu_context[user] = (time.time(), ["Nasi Goreng", "Rendang", "Sate Ayam"])
    ...
    assert kwargs["dish_names"] == ["Nasi Goreng", "Sate Ayam"]
```

**修改后**：
```python
def test_order_with_menu_context_enqueues_phrase(client):
    """保存菜单上下文后，回复 'order 1,2' 应触发 generate_phrase BackgroundTask。"""
    c, (_, fake_phrase) = client
    user = "whatsapp:+8613800000073"
    update_user_profile(user, allergen_list="peanut", ui_language="en")

    # menu_context 升级为 list[dict]，order N 引用列表序号，后端从 dict 拿 original_name
    c.app.state.menu_context[user] = (time.time(), [
        {"seq": 1, "original_number": "5", "original_name": "Nasi Goreng",
         "translated_name": "Fried Rice", "safety": "safe"},
        {"seq": 2, "original_number": None, "original_name": "Rendang",
         "translated_name": "Beef Rendang", "safety": "caution"},
        {"seq": 3, "original_number": "7", "original_name": "Sate Ayam",
         "translated_name": "Chicken Satay", "safety": "safe"},
    ])

    r = c.post("/webhook", data={"From": user, "Body": "order 1,3", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    fake_phrase.assert_awaited_once()
    kwargs = fake_phrase.await_args.kwargs
    assert kwargs["whatsapp_id"] == user
    assert kwargs["dish_names"] == ["Nasi Goreng", "Sate Ayam"]
    assert kwargs["allergens"] == "peanut"
```

同样修改 `test_order_invalid_index` 和 `test_order_single_digit` 中 `menu_context` 的赋值（把 `["Dish A", "Dish B"]` 改成 dict 列表）。具体内容如下：

```python
def test_order_invalid_index(client):
    c, _ = client
    user = "whatsapp:+8613800000074"
    c.app.state.menu_context[user] = (time.time(), [
        {"seq": 1, "original_number": None, "original_name": "Dish A",
         "translated_name": "甲", "safety": "safe"},
        {"seq": 2, "original_number": None, "original_name": "Dish B",
         "translated_name": "乙", "safety": "safe"},
    ])
    r = c.post("/webhook", data={"From": user, "Body": "order 99", "NumMedia": "0"})
    text = _decoded(r)
    assert "2" in text


def test_order_single_digit(client):
    """'1' 单个数字应等价于 'order 1'。"""
    c, (_, fake_phrase) = client
    user = "whatsapp:+8613800000075"
    c.app.state.menu_context[user] = (time.time(), [
        {"seq": 1, "original_number": None, "original_name": "Dish X",
         "translated_name": "X", "safety": "safe"},
        {"seq": 2, "original_number": None, "original_name": "Dish Y",
         "translated_name": "Y", "safety": "safe"},
    ])
    r = c.post("/webhook", data={"From": user, "Body": "2", "NumMedia": "0"})
    assert r.status_code == 200
    fake_phrase.assert_awaited_once()
    kwargs = fake_phrase.await_args.kwargs
    assert kwargs["dish_names"] == ["Dish Y"]
```

- [ ] **Step 5.2：跑测试验证失败**

```bash
.venv/bin/pytest verify_bot.py -k "analyze_and_reply or extract_dish_names_removed or order_with_menu_context or order_invalid_index or order_single_digit" -v --tb=short 2>&1 | tail -30
```

预期：新增 3 个测试与既有 3 个 order 测试均失败（dict vs str 不匹配、renderer 未调用、extract_dish_names 仍存在）。

- [ ] **Step 5.3：提交测试文件**

```bash
git add verify_bot.py
git commit -m "$(cat <<'EOF'
test(menu_service): assert renderer + dict-typed menu_context contract

- analyze_and_reply consumes MenuReport, hands str to renderer,
  stores list[dict] into menu_context (not list[str])
- analyze_and_reply forwards str error from ai_engine directly to user
- extract_dish_names symbol no longer exists on menu_service
- order N tests upgraded: menu_context fixture now list[dict],
  order resolves dish_names through dict["original_name"]

为 menu_service schema 升级钉契约：
- analyze_and_reply 接 MenuReport 后调 renderer 渲染，存 list[dict] 上下文
- ai_engine 错误路径（str）直接转发用户，不走 renderer
- extract_dish_names 函数应已删除
- order N 既有测试改为 list[dict] 上下文，通过 original_name 解析

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

- [ ] **Step 5.4：改写 menu_service.py**

打开 `menu_service.py`，做以下改动：

1. 顶部 import 部分新增：
```python
import renderer
from ai_engine import MenuReport
```

2. **删除** 现有 `_DISH_LINE_RE` / `_DISH_NAME_SPLIT_RE` / `_MAX_EXTRACTED_DISHES` 常量（约 24-26 行）。

3. **删除** 整个 `extract_dish_names` 函数（约 65-83 行）。

4. **改写** `analyze_and_reply` 函数为：

```python
async def analyze_and_reply(
    http: aiohttp.ClientSession,
    twilio: TwilioClient,
    whatsapp_id: str,
    media_url: str,
    allergens: str,
    target_lang: str,
    home_currency: str,
    exchange_rate: float | None,
    grounding: str | None,
    on_dishes_extracted: Callable[[str, list[dict]], Awaitable[None]] | None = None,
) -> None:
    """核心流程：下载图片 → Gemini 推理（schema 化）→ 渲染 → 发回用户 → 存 dict 上下文。"""
    logger.info(
        "analyze_and_reply start user=%s lang=%s currency=%s",
        whatsapp_id, target_lang, home_currency,
    )

    image_bytes = await download_twilio_media(http, media_url)
    result = await analyze_menu_with_allergens(
        image_bytes, allergens, target_lang, home_currency, exchange_rate, grounding,
    )

    # 错误路径：ai_engine 返回 str（friendly message），直接转发
    if isinstance(result, str):
        await send_whatsapp(twilio, whatsapp_id, result)
        logger.info("analyze_and_reply forwarded engine error user=%s", whatsapp_id)
        return

    # 成功路径：result 是 MenuReport，渲染为 WhatsApp 文本
    text = renderer.render_menu_report(result, target_lang)
    await send_whatsapp(twilio, whatsapp_id, text)

    if on_dishes_extracted:
        dishes_for_context = [
            {
                "seq": d.seq,
                "original_number": d.original_number,
                "original_name": d.original_name,
                "translated_name": d.translated_name,
                "safety": d.safety.value,
            }
            for d in result.dishes
        ]
        try:
            await on_dishes_extracted(whatsapp_id, dishes_for_context)
            logger.info(
                "menu context saved user=%s dishes=%d", whatsapp_id, len(dishes_for_context),
            )
        except Exception:
            logger.exception("save menu context failed user=%s", whatsapp_id)

    logger.info("analyze_and_reply done user=%s bytes=%d", whatsapp_id, len(text))
```

5. **注意**：原函数顶部有 `from i18n import t` + `report = report + t("disclaimer", target_lang)` 把免责声明拼到报告末尾。改造后免责声明由 `renderer.render_menu_report` 内部追加（已通过 Task 3），所以 menu_service 不再需要单独拼接。可以**移除** menu_service 中 `from i18n import t` 这一 import（如果其他函数没用到），以及任何对 `disclaimer` 的拼接。

> 验证：在 `menu_service.py` 中 grep 是否还用 `t(`：
> ```bash
> grep -n "from i18n\|t(" menu_service.py
> ```
> 若 `generate_phrase_and_reply` 仍用 `t(...)`，保留 import；否则删除。

- [ ] **Step 5.5：跑测试验证通过**

```bash
.venv/bin/pytest verify_bot.py -v --tb=short 2>&1 | tail -30
```

预期：全部测试通过（包括 Task 1-4 新增的 + Task 5 新增的 3 个 + 已修改的 3 个 order N 测试）。

- [ ] **Step 5.6：提交 menu_service.py**

```bash
git add menu_service.py
git commit -m "$(cat <<'EOF'
refactor(menu_service): consume MenuReport via renderer; store dict context

- analyze_and_reply now expects ai_engine to return MenuReport | str
  * MenuReport -> renderer.render_menu_report -> send_whatsapp
  * str (friendly error) -> forward directly to user
- menu_context payload upgraded from list[str] to list[dict]:
  {seq, original_number, original_name, translated_name, safety}
  Enables subsequent `order N` to use original_name and `tell N`
  to look up dishes by seq
- Drops extract_dish_names() and its regex constants — schema makes
  post-hoc text scraping unnecessary
- Disclaimer is now appended inside renderer; menu_service no longer
  concatenates t("disclaimer", ...)

menu_service 适配 schema 化输出：
- analyze_and_reply 按 MenuReport | str 分支处理
- menu_context 升级为 list[dict]，承载 seq/编号/原文/译文/安全等字段
- 删除 extract_dish_names 与相关正则常量
- disclaimer 拼接移交 renderer

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 6: main.py order N 适配 dict 上下文

**Files:**
- Modify: `main.py`（仅 order 分支拿 original_name；图片分支 `_save_dishes` 签名）

**Spec 引用：** §2.6

> 本 task 只动 main.py 一个文件。若 Task 5 已正常工作，这里的改动应该很小：主要是 order N 引用 menu_context 中 dict 的 `original_name` 而非 str 本身。

> ⚠️ Task 5 的测试 `test_order_with_menu_context_enqueues_phrase` 已经间接覆盖了 main.py 的 order 分支，所以本 task 不再单独加测试，直接改实现 + 跑回归。

---

- [ ] **Step 6.1：改写 main.py 的 order N 分支**

打开 `main.py`，定位到 `# 2c3. 点餐话术：'order 1,3' 或单个数字 '1'`（约第 316 行）。

**修改前**：
```python
if text_lower.startswith(_ORDER_PREFIX) or text_lower.isdigit():
    menu_names = _get_menu_context(app, whatsapp_id)
    if not menu_names:
        return _twiml(t("no_recent_menu", lang))

    order_text = f"order {text_lower}" if text_lower.isdigit() else text_lower
    indices = _parse_order_indices(order_text, max_index=len(menu_names))
    if not indices:
        return _twiml(t("order_invalid", lang, max_index=len(menu_names)))

    selected = [menu_names[i] for i in indices]
    ...
    background_tasks.add_task(
        ...
        dish_names=selected,
        ...
    )
```

**修改后**：
```python
if text_lower.startswith(_ORDER_PREFIX) or text_lower.isdigit():
    menu_dicts = _get_menu_context(app, whatsapp_id)
    if not menu_dicts:
        return _twiml(t("no_recent_menu", lang))

    order_text = f"order {text_lower}" if text_lower.isdigit() else text_lower
    indices = _parse_order_indices(order_text, max_index=len(menu_dicts))
    if not indices:
        return _twiml(t("order_invalid", lang, max_index=len(menu_dicts)))

    selected_original_names = [menu_dicts[i]["original_name"] for i in indices]
    dest_lang = _infer_destination_lang(lang)
    background_tasks.add_task(
        _safe_background_run,
        app.state.twilio,
        whatsapp_id,
        menu_service.generate_phrase_and_reply,
        twilio=app.state.twilio,
        whatsapp_id=whatsapp_id,
        dish_names=selected_original_names,
        allergens=user_allergens,
        destination_lang=dest_lang,
        user_lang=lang,
    )
    logger.info("phrase scheduled user=%s dishes=%d", whatsapp_id, len(selected_original_names))
    return _twiml(t("generating_phrase", lang, count=len(selected_original_names)))
```

也确认 `_save_dishes` 闭包（约第 231 行）签名仍兼容 list[dict]：

```python
async def _save_dishes(wid: str, dishes: list[dict]) -> None:
    _save_menu_context(app, wid, dishes)
```

注解从 `list[str]` 改为 `list[dict]`（Python 运行时不影响，仅类型提示）。

`_save_menu_context` / `_get_menu_context` / `_clear_menu_context` 三个辅助函数对元素类型不敏感，不需要改动。

- [ ] **Step 6.2：跑测试验证通过**

```bash
.venv/bin/pytest verify_bot.py -v --tb=short 2>&1 | tail -20
```

预期：所有测试通过（包括已修改的 order N 测试和新增的 analyze_and_reply 测试）。

- [ ] **Step 6.3：提交 main.py**

```bash
git add main.py
git commit -m "$(cat <<'EOF'
refactor(main): order N pulls original_name from dict-typed menu_context

- _save_dishes signature: list[str] -> list[dict]
- order branch indexes into dict["original_name"] to construct dish_names
  passed to generate_phrase_and_reply (phrase_generator already expects
  original-language names for restaurant communication)
- Local variable rename: menu_names -> menu_dicts for clarity

main.py 适配 menu_context dict 升级：
- _save_dishes 闭包类型注解改 list[dict]
- order N 分支从 dict["original_name"] 取原文菜名传给 phrase_generator
  （服务员看不懂译文，原文是点餐时唯一稳定的锚点）
- 变量重命名 menu_names -> menu_dicts

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 7: main.py 新老用户 onboarding 分支 + 拍摄 tips

**Files:**
- Modify: `verify_bot.py`（新增 3 个 onboarding 分支测试）
- Modify: `main.py`（new-user / returning-user 分支 + 图片路径 BackgroundTasks 序列）

**Spec 引用：** §1

---

- [ ] **Step 7.1：在 verify_bot.py 中新增 onboarding 测试**

末尾追加：

```python
# ========== onboarding 新老用户分支 ==========

def test_new_user_first_text_includes_photo_tips_full(client):
    """新用户首次发文本，响应应包含详细 6 条拍摄 tips 的关键标记。"""
    c, _ = client
    r = c.post("/webhook", data={
        "From": "whatsapp:+8613800000200",
        "Body": "hi",
        "NumMedia": "0",
    })
    text = _decoded(r)
    assert "整页" in text or "full page" in text.lower(), text


def test_returning_user_text_includes_photo_tips_short(client):
    """老用户文本 onboarding 应含简短 tips，不含详细 6 条。"""
    c, _ = client
    user = "whatsapp:+8613800000201"
    update_user_profile(user, ui_language="zh")  # 触发"老用户"判定
    r = c.post("/webhook", data={"From": user, "Body": "hi", "NumMedia": "0"})
    text = _decoded(r)
    assert "拍照小贴士" in text or "Photo tip" in text
    # 详细版的 6 条特征关键词不应同时出现
    assert "覆膜" not in text  # photo_tips_full 中"覆膜菜单"的关键词


def test_new_user_first_image_schedules_onboarding_before_analysis(client, monkeypatch):
    """新用户首次发图：BackgroundTasks 中先发 welcome+tips，再调 analyze_and_reply。"""
    c, (fake_analyze, _) = client

    # 用一个有序列表记录调用顺序
    call_order: list[str] = []

    async def fake_send_whatsapp(twilio, to, body):
        if "整页" in body or "full page" in body.lower():
            call_order.append("onboarding")
        else:
            call_order.append(f"send:{body[:30]}")

    monkeypatch.setattr(menu_svc_mod, "send_whatsapp", fake_send_whatsapp)

    async def fake_analyze_tracking(*_a, **_kw):
        call_order.append("analyze")
        return None
    monkeypatch.setattr(menu_svc_mod, "analyze_and_reply", fake_analyze_tracking)

    r = c.post("/webhook", data={
        "From": "whatsapp:+8613800000202",
        "NumMedia": "1",
        "MediaUrl0": "http://twilio/img.jpg",
    })
    assert r.status_code == 200

    # 等 BackgroundTasks 执行（TestClient 同步触发 background_tasks 完成）
    # onboarding 必须出现在 analyze 之前
    assert "onboarding" in call_order, call_order
    assert "analyze" in call_order, call_order
    assert call_order.index("onboarding") < call_order.index("analyze")


def test_returning_user_image_does_not_send_onboarding(client, monkeypatch):
    """老用户发图：BackgroundTasks 只调 analyze_and_reply，不发 onboarding。"""
    c, _ = client
    user = "whatsapp:+8613800000203"
    update_user_profile(user, ui_language="zh")  # 老用户

    sent_bodies: list[str] = []

    async def fake_send_whatsapp(twilio, to, body):
        sent_bodies.append(body)

    monkeypatch.setattr(menu_svc_mod, "send_whatsapp", fake_send_whatsapp)

    r = c.post("/webhook", data={
        "From": user, "NumMedia": "1", "MediaUrl0": "http://twilio/img.jpg",
    })
    assert r.status_code == 200
    # 老用户路径不应有任何 onboarding 消息
    assert not any("整页" in b or "full page" in b.lower() for b in sent_bodies)
```

- [ ] **Step 7.2：跑测试验证失败**

```bash
.venv/bin/pytest verify_bot.py -k "new_user_first or returning_user" -v --tb=short 2>&1 | tail -20
```

预期：4 个新测试失败（当前 main.py 没有 tips 路径 + 新用户首发图也不发 onboarding）。

- [ ] **Step 7.3：提交测试文件**

```bash
git add verify_bot.py
git commit -m "$(cat <<'EOF'
test(main): assert new-user onboarding splits image flow with tips

- New user first text response contains photo_tips_full marker (整页)
- Returning user text contains photo_tips_short marker, not the full 6-line
- New user first image: BackgroundTasks fires onboarding+tips first,
  then analyze_and_reply (verified via call-order list)
- Returning user image: no onboarding sent before analyze

为 main.py 新老用户分支钉契约：
- 新用户首文本含详细 6 条 tips 关键词
- 老用户文本含简短 tips 而非详细版
- 新用户首图 BackgroundTasks 顺序：onboarding → analyze
- 老用户图片不发 onboarding（不打扰）

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

- [ ] **Step 7.4：改写 main.py 新老用户分支**

打开 `main.py`，定位到 `profile = get_user_profile(whatsapp_id)`（约第 204 行）。

在 `app = request.app`（约第 217 行）之前添加 `is_new_user` 判定：

**修改前**：
```python
    whatsapp_id = From
    profile = get_user_profile(whatsapp_id)
    user_allergens = (profile or {}).get("allergen_list") or "None specified"
    if profile is None:
        # 首次交互：脚本嗅探 + 国家码启发式
        lang = detect_initial_language(...)
        if lang != "en":
            update_user_profile(whatsapp_id, ui_language=lang)
            logger.info("language auto-detected user=%s lang=%s", whatsapp_id, lang)
    else:
        lang = _user_lang(profile)

    app = request.app
```

**修改后**（增加 `is_new_user` 标记）：
```python
    whatsapp_id = From
    profile = get_user_profile(whatsapp_id)
    is_new_user = profile is None
    user_allergens = (profile or {}).get("allergen_list") or "None specified"
    if is_new_user:
        # 首次交互：脚本嗅探 + 国家码启发式
        lang = detect_initial_language(
            whatsapp_id, Body, set(settings.supported_languages)
        )
        if lang != "en":
            update_user_profile(whatsapp_id, ui_language=lang)
            logger.info("language auto-detected user=%s lang=%s", whatsapp_id, lang)
    else:
        lang = _user_lang(profile)

    app = request.app
```

**图片分支**（约第 220-251 行）改造：

新增一个本地 async helper（**放在 `whatsapp_webhook` 函数内、`# --- 情况 1：图片 ---` 之前**）：

```python
    async def _new_user_pre_analysis(twilio_client, wid: str, ui_lang: str):
        """新用户首发图片：先发 welcome+tips，再继续 analyze。"""
        try:
            body = t("welcome_new", ui_lang) + t("photo_tips_full", ui_lang)
            await menu_service.send_whatsapp(twilio_client, wid, body)
        except Exception:
            logger.exception("new-user onboarding send failed user=%s", wid)
```

**图片分支修改**：

修改前 `background_tasks.add_task(...)` 一行（约 234 行）只调度 `analyze_and_reply`。

修改为先安排 onboarding（如新用户），再安排 analyze。但 BackgroundTasks 是 FIFO 顺序执行的，所以两次 `add_task` 即可：

```python
    # --- 情况 1：图片 ---
    if NumMedia > 0 and MediaUrl0:
        ok, remaining = check_and_reserve_usage(whatsapp_id, settings.daily_limit)
        if not ok:
            logger.info("daily limit hit user=%s", whatsapp_id)
            return _twiml(t("limit_reached", lang, limit=settings.daily_limit))

        user_currency = (profile or {}).get("home_currency") or "USD"
        exchange_rate = None
        if user_currency != "IDR" and app.state.exchange_rates:
            exchange_rate = app.state.exchange_rates.get(user_currency)

        async def _save_dishes(wid: str, dishes: list[dict]) -> None:
            _save_menu_context(app, wid, dishes)

        # 新用户：先安排 onboarding+tips 推送，再走 analyze
        if is_new_user:
            background_tasks.add_task(
                _new_user_pre_analysis,
                app.state.twilio,
                whatsapp_id,
                lang,
            )
            # 把新用户标记落库，防止下一张图重复发 onboarding
            update_user_profile(whatsapp_id)

        background_tasks.add_task(
            _safe_background_run,
            app.state.twilio,
            whatsapp_id,
            menu_service.analyze_and_reply,
            http=app.state.http,
            twilio=app.state.twilio,
            whatsapp_id=whatsapp_id,
            media_url=MediaUrl0,
            allergens=user_allergens,
            target_lang=lang,
            home_currency=user_currency,
            exchange_rate=exchange_rate,
            grounding=app.state.grounding,
            on_dishes_extracted=_save_dishes,
        )
        logger.info("analyze scheduled user=%s remaining=%d new=%s", whatsapp_id, remaining, is_new_user)
        return _twiml(t("analyzing", lang, remaining=remaining))
```

**文本分支 onboarding 兜底**（约第 344-352 行）改造：

修改前：
```python
        # 2d. Onboarding / 帮助
        update_user_profile(whatsapp_id)
        is_new = profile is None
        greeting = t("welcome_new", lang) if is_new else t("welcome_back", lang)
        return _twiml(
            greeting
            + t("guide", lang, allergens=user_allergens, limit=settings.daily_limit)
            + t("help_hint", lang)
        )
```

修改后：
```python
        # 2d. Onboarding / 帮助
        update_user_profile(whatsapp_id)
        if is_new_user:
            greeting = t("welcome_new", lang)
            tips = t("photo_tips_full", lang)
        else:
            greeting = t("welcome_back", lang)
            tips = t("photo_tips_short", lang)
        return _twiml(
            greeting
            + t("guide", lang, allergens=user_allergens, limit=settings.daily_limit)
            + tips
            + t("help_hint", lang)
        )
```

- [ ] **Step 7.5：跑测试验证通过**

```bash
.venv/bin/pytest verify_bot.py -v --tb=short 2>&1 | tail -30
```

预期：所有测试通过。

如果 `test_new_user_first_image_schedules_onboarding_before_analysis` 仍失败，原因通常是 TestClient 对 BackgroundTasks 的同步执行序问题——确认 `background_tasks.add_task` 顺序确实是 `_new_user_pre_analysis` 在 `_safe_background_run` 之前。

- [ ] **Step 7.6：提交 main.py**

```bash
git add main.py
git commit -m "$(cat <<'EOF'
feat(main): split new-user image flow with onboarding+tips, branch text

Image branch:
- New user: schedule onboarding-with-photo-tips BackgroundTask BEFORE
  analyze, so user receives welcome+tips while AI is still working
- update_user_profile() called immediately on first image so a rapid
  second image (within seconds) does not re-trigger onboarding
- Returning user: unchanged (just analyze + ACK)

Text branch:
- New user: existing welcome_new + guide now also appends photo_tips_full
- Returning user: welcome_back + guide + photo_tips_short (1-line nudge)

新老用户分支：
图片：
- 新用户首发图前置推送 welcome_new + photo_tips_full（在 analyze 之前）
- 落 profile 防止短时间内连发多张重复触发 onboarding
- 老用户路径不变，不打扰
文本：
- 新用户：welcome_new + guide + photo_tips_full + help_hint
- 老用户：welcome_back + guide + photo_tips_short + help_hint

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 8: tell N 命令 + dish_lore.py（拆 4 个文件，4 次提交）

**Files:**
- Modify: `verify_bot.py`（新增 tell N 路由测试 + dish_lore 模块测试）
- Create: `dish_lore.py`
- Modify: `menu_service.py`（新增 `generate_dish_lore_and_reply` 包装）
- Modify: `main.py`（新增 `tell N` 路由）

**Spec 引用：** §3

> 本 Task 涉及 4 个文件。按"一文件一提交"规则拆成：test (verify_bot.py) → dish_lore.py → menu_service.py → main.py 四次 commit。

---

- [ ] **Step 8.1：在 verify_bot.py 中新增 tell N 测试**

末尾追加：

```python
# ========== tell N 命令 ==========

def _seed_menu_context_for_tell(c, user):
    """供 tell N 测试用的最小 menu_context fixture。"""
    c.app.state.menu_context[user] = (time.time(), [
        {"seq": 1, "original_number": "5", "original_name": "Nasi Goreng",
         "translated_name": "印尼炒饭", "safety": "safe"},
        {"seq": 2, "original_number": None, "original_name": "Sate Babi",
         "translated_name": "猪肉沙嗲", "safety": "unsafe"},
    ])


def test_tell_invalid_format_returns_help(client):
    """'tell abc' 等无法解析 → tell_invalid 文案。"""
    c, _ = client
    user = "whatsapp:+8613800000300"
    update_user_profile(user, ui_language="zh")
    _seed_menu_context_for_tell(c, user)

    r = c.post("/webhook", data={"From": user, "Body": "tell abc", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "格式错误" in text or "Invalid format" in text


def test_tell_with_no_menu_returns_no_recent(client):
    """无 menu_context 时 'tell 1' → tell_no_menu_or_invalid 文案。"""
    c, _ = client
    user = "whatsapp:+8613800000301"
    update_user_profile(user, ui_language="zh")
    # 故意不 seed menu_context
    r = c.post("/webhook", data={"From": user, "Body": "tell 1", "NumMedia": "0"})
    text = _decoded(r)
    assert "请先发菜单照片" in text or "menu photo first" in text.lower()


def test_tell_out_of_range_returns_no_recent(client):
    """'tell 99' 越界 → tell_no_menu_or_invalid。"""
    c, _ = client
    user = "whatsapp:+8613800000302"
    update_user_profile(user, ui_language="zh")
    _seed_menu_context_for_tell(c, user)

    r = c.post("/webhook", data={"From": user, "Body": "tell 99", "NumMedia": "0"})
    text = _decoded(r)
    assert "1-2" in text or "(1-2)" in text  # max_index 占位被代入


def test_tell_valid_schedules_dish_lore(client, monkeypatch):
    """'tell 1' 触发 menu_service.generate_dish_lore_and_reply。"""
    c, _ = client
    user = "whatsapp:+8613800000303"
    update_user_profile(user, ui_language="zh")
    _seed_menu_context_for_tell(c, user)

    fake_lore = AsyncMock(return_value=None)
    monkeypatch.setattr(menu_svc_mod, "generate_dish_lore_and_reply", fake_lore)

    r = c.post("/webhook", data={"From": user, "Body": "tell 1", "NumMedia": "0"})
    text = _decoded(r)
    assert r.status_code == 200
    assert "印尼炒饭" in text  # generating_lore 文案带 {dish} 占位

    fake_lore.assert_awaited_once()
    kwargs = fake_lore.await_args.kwargs
    assert kwargs["whatsapp_id"] == user
    assert kwargs["dish"]["original_name"] == "Nasi Goreng"
    assert kwargs["user_lang"] == "zh"


def test_tell_does_not_consume_daily_quota(client, monkeypatch):
    """额度为 0 时 'tell N' 仍能正常工作（不调 check_and_reserve_usage）。"""
    c, _ = client
    user = "whatsapp:+8613800000304"
    update_user_profile(user, ui_language="zh")
    _seed_menu_context_for_tell(c, user)

    # 把额度耗光
    for _ in range(settings.daily_limit + 5):
        check_and_reserve_usage(user, settings.daily_limit)

    fake_lore = AsyncMock(return_value=None)
    monkeypatch.setattr(menu_svc_mod, "generate_dish_lore_and_reply", fake_lore)

    r = c.post("/webhook", data={"From": user, "Body": "tell 1", "NumMedia": "0"})
    assert r.status_code == 200
    fake_lore.assert_awaited_once()  # 即便额度耗尽，tell N 仍然执行


# ========== dish_lore 模块本身 ==========

@pytest.mark.asyncio
async def test_dish_lore_returns_string_on_success(monkeypatch):
    """dish_lore.generate_dish_lore 成功时返回纯字符串。"""
    import dish_lore

    fake_response = MagicMock()
    fake_response.text = "🍳 *食材与烹饪* ... 📜 *历史起源* ... 💡 *旅客小贴士* ..."

    async def fake_generate(*_a, **_kw):
        return fake_response

    monkeypatch.setattr(dish_lore._client.aio.models, "generate_content", fake_generate)

    result = await dish_lore.generate_dish_lore(
        original_name="Nasi Goreng",
        translated_name="印尼炒饭",
        user_lang="zh",
        allergens="peanut",
    )
    assert isinstance(result, str)
    assert "食材" in result or "🍳" in result


@pytest.mark.asyncio
async def test_dish_lore_returns_friendly_on_api_error(monkeypatch):
    """Gemini API 异常时返回友好提示，不抛。"""
    import dish_lore
    from google.genai import errors as genai_errors

    async def fake_generate(*_a, **_kw):
        raise genai_errors.APIError(429, {"error": {"message": "rate"}}, response_json={})

    monkeypatch.setattr(dish_lore._client.aio.models, "generate_content", fake_generate)
    result = await dish_lore.generate_dish_lore("X", "X", "zh", "")
    assert "⚠️" in result
```

- [ ] **Step 8.2：跑测试验证失败**

```bash
.venv/bin/pytest verify_bot.py -k "tell_ or dish_lore" -v --tb=short 2>&1 | tail -25
```

预期：7 个 tell/dish_lore 测试失败（dish_lore 模块未创建 + main.py 没 tell 路由）。

- [ ] **Step 8.3：提交测试文件**

```bash
git add verify_bot.py
git commit -m "$(cat <<'EOF'
test(tell_n): cover tell N route + dish_lore module contract

Routing (main.py):
- 'tell abc' -> tell_invalid response
- 'tell 1' without recent menu -> tell_no_menu_or_invalid
- 'tell 99' out of range -> tell_no_menu_or_invalid with max_index
- 'tell 1' valid -> generating_lore ACK + schedules dish_lore task,
  forwarding the resolved dish dict to generate_dish_lore_and_reply
- 'tell N' executes even when daily quota is exhausted

dish_lore module:
- Success path returns plain string (rendered text)
- APIError path returns friendly string (no exception)

为 tell N 路由 + dish_lore 模块新增 7 个测试钉契约：
- 格式错误 / 无上下文 / 越界三档错误返回
- 合法 tell 1 触发 BackgroundTask，传递解析出的 dish dict
- 额度耗尽不影响 tell（不计入额度）
- dish_lore 成功返回字符串、API 错误返回友好提示

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

- [ ] **Step 8.4：创建 dish_lore.py**

```python
"""菜品背景知识生成（tell N 命令的核心）。

按原文菜名 + 译文 + 用户语言调用 Gemini，输出 5 个维度的全景介绍：
食材/烹饪、历史起源、地理风土、文化宗教、旅客小贴士。

与 ai_engine 不同，本模块不走 schema —— 输出是自由叙事，
schema 反而会限制文化表达的丰富性。
"""
from __future__ import annotations

import logging

from google import genai
from google.genai import errors, types

from ai_engine import _build_http_options
from config import settings

logger = logging.getLogger(__name__)

_client = genai.Client(
    api_key=settings.gemini_api_key, http_options=_build_http_options(),
)

_PROMPT_TEMPLATE = """You are a Michelin chef, cultural anthropologist, and travel guide.

Dish: {original_name} (translation: {translated_name})
Output language: {user_lang}
User's allergens: {allergens}

Write a structured introduction in {user_lang}, covering these 5 sections in order. Total length ~1200 characters.

1. *🍳 Ingredients & Cooking* — key ingredients (especially hidden ones), cooking technique, regional preparation variants
2. *📜 Origin & History* — origin story, how the dish evolved into its current form
3. *🗺️ Regional Style* — concrete examples of how this dish differs across regions / cities / islands
4. *🛕 Cultural Context* — religious significance, festive occasions, social rituals, who typically eats it
5. *💡 Traveler Tips* — typical price range in local currency, ideal pairings (drinks/sides), hygiene caution, ordering etiquette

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
    """单次 Gemini 调用，返回 WhatsApp 友好的菜品背景介绍。

    失败路径返回面向用户的提示字符串（不抛）。
    """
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

    text = response.text
    if not text:
        logger.warning("dish_lore empty response")
        return "⚠️ 未能生成菜品介绍，请稍后重试。"
    return text
```

跑 dish_lore 单测：

```bash
.venv/bin/pytest verify_bot.py::test_dish_lore_returns_string_on_success verify_bot.py::test_dish_lore_returns_friendly_on_api_error -v --tb=short
```

预期：2 个 dish_lore 测试通过。tell N 路由测试此时仍失败（main.py 未改）。

- [ ] **Step 8.5：提交 dish_lore.py**

```bash
git add dish_lore.py
git commit -m "$(cat <<'EOF'
feat(dish_lore): new module for tell N command, generates 5-section background

generate_dish_lore() single-shot Gemini call producing WhatsApp markdown.
Five sections in target language: ingredients & cooking, origin & history,
regional style, cultural context, traveler tips. ~1200 char budget.

Unlike ai_engine.analyze_menu_with_allergens this does NOT use response_schema:
the output is free-form cultural narrative where schema would harm expression
quality. temperature=0.6 (vs 0.3 for menu analysis) for richer storytelling.

Failure paths (APIError, empty text, unexpected exception) return user-facing
friendly strings — no exception escapes to caller.

新建 dish_lore 模块支持 tell N 命令：
- 单次 Gemini 调用产出 5 段菜品背景（食材/历史/地理/文化/旅客小贴士）
- 总长 ~1200 字符，WhatsApp markdown 格式
- 不走 schema（文化叙事需要自由表达，schema 会限制）
- temperature 0.6 高于菜单分析的 0.3
- 所有失败路径转友好字符串，不抛异常

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

- [ ] **Step 8.6：在 menu_service.py 中新增 `generate_dish_lore_and_reply`**

打开 `menu_service.py`，在 `generate_phrase_and_reply` 函数之后新增：

```python
async def generate_dish_lore_and_reply(
    twilio: TwilioClient,
    whatsapp_id: str,
    dish: dict,
    user_allergens: str,
    user_lang: str,
) -> None:
    """tell N 命令的处理：调 dish_lore 生成菜品背景介绍并回发。"""
    from dish_lore import generate_dish_lore

    logger.info(
        "generate_dish_lore_and_reply start user=%s dish=%s lang=%s",
        whatsapp_id, dish.get("original_name"), user_lang,
    )
    report = await generate_dish_lore(
        original_name=dish["original_name"],
        translated_name=dish["translated_name"],
        user_lang=user_lang,
        allergens=user_allergens,
    )
    await send_whatsapp(twilio, whatsapp_id, report)
    logger.info("generate_dish_lore_and_reply done user=%s", whatsapp_id)
```

- [ ] **Step 8.7：提交 menu_service.py**

```bash
git add menu_service.py
git commit -m "$(cat <<'EOF'
feat(menu_service): add generate_dish_lore_and_reply wrapper for tell N

Thin wrapper that:
1. Imports dish_lore lazily (avoid circular at module load)
2. Calls generate_dish_lore() with dict-typed dish from menu_context
3. Forwards the resulting text via send_whatsapp (auto-splits >1500 chars)

Mirrors the pattern of analyze_and_reply / generate_phrase_and_reply
so main.py can schedule it the same way through _safe_background_run.

为 tell N 添加 menu_service 包装：
- 懒加载 dish_lore 避免循环 import
- 调 generate_dish_lore，传 menu_context 中 dict 字段
- 通过 send_whatsapp 自动分段发送（>1500 字符自动拆）

风格与 analyze_and_reply / generate_phrase_and_reply 一致，
main.py 可用同样的 _safe_background_run 模式调度。

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

- [ ] **Step 8.8：在 main.py 中新增 `tell N` 路由**

打开 `main.py`，在文件头部常量区添加：

```python
_TELL_PREFIX = "tell"
_TELL_ARGS_RE = re.compile(r"^\s*tell\s+(\d+)\s*$", re.IGNORECASE)
```

（紧贴 `_ORDER_PREFIX = "order"` 之后）

在文本分支中，定位到 `# 2c3. 点餐话术：'order 1,3' 或单个数字 '1'` 分支之后、`# 2d. Onboarding / 帮助` 之前，插入新分支：

```python
        # 2c4. 菜品背景介绍：'tell N'（不计入每日额度）
        if text_lower.startswith(_TELL_PREFIX):
            m = _TELL_ARGS_RE.match(text_raw)
            if not m:
                return _twiml(t("tell_invalid", lang))
            idx = int(m.group(1)) - 1
            menu_dicts = _get_menu_context(app, whatsapp_id)
            if not menu_dicts or idx < 0 or idx >= len(menu_dicts):
                return _twiml(
                    t("tell_no_menu_or_invalid", lang, max_index=len(menu_dicts))
                )
            dish = menu_dicts[idx]
            background_tasks.add_task(
                _safe_background_run,
                app.state.twilio,
                whatsapp_id,
                menu_service.generate_dish_lore_and_reply,
                twilio=app.state.twilio,
                whatsapp_id=whatsapp_id,
                dish=dish,
                user_allergens=user_allergens,
                user_lang=lang,
            )
            logger.info("tell scheduled user=%s seq=%d dish=%s",
                        whatsapp_id, idx + 1, dish["original_name"])
            return _twiml(t("generating_lore", lang, dish=dish["translated_name"]))
```

> 注意：`tell` 分支必须在 `order` 分支**之后**。`order` 分支命中条件含 `text_lower.isdigit()`，单数字 "1" 会被 order 优先匹配，这是既有行为，不影响 tell 必须显式带 `tell` 前缀。

- [ ] **Step 8.9：跑全量测试验证**

```bash
.venv/bin/pytest verify_bot.py -v --tb=short 2>&1 | tail -30
```

预期：所有测试通过。

特别确认：
- 5 个 tell N 路由测试 通过
- 2 个 dish_lore 单测 通过
- 既有 order N / image / onboarding 测试 不退化

- [ ] **Step 8.10：提交 main.py**

```bash
git add main.py
git commit -m "$(cat <<'EOF'
feat(main): add tell N route for dish background lookup

- _TELL_PREFIX = "tell" + _TELL_ARGS_RE pattern '^tell <number>$'
- New branch placed after order N, before onboarding fallback
- tell N does NOT consume daily quota (no check_and_reserve_usage call)
  Implicit rate limiting: menu_context size (5-10 dishes typical) and
  30min TTL bound the burst, and menu_context only fills from successful
  image analyses (which DO consume quota)
- Error paths return synchronous TwiML (tell_invalid /
  tell_no_menu_or_invalid). Success path returns generating_lore ACK
  while BackgroundTask invokes menu_service.generate_dish_lore_and_reply
- Looks up dish from list[dict] menu_context by 1-based index

新增 tell N 命令路由：
- 不计入每日额度（隐性约束：menu_context 容量 + 30 分钟 TTL；
  且 menu_context 仅由耗额度的图片分析填充，刷量路径已被卡）
- 错误（格式/无上下文/越界）即时同步返回
- 成功：generating_lore ACK + BackgroundTask 调 generate_dish_lore_and_reply
- 通过 1-based 序号在 list[dict] 中定位菜品

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 9: 端到端回归（手动）

**Files:** 无代码改动，仅文档记录

**Spec 引用：** §7.3、§9 Step 7

> 这是 plan 的最后一步：拿 3 张真实菜单图过端到端流程，确认整套链路在生产配置下行得通。

---

- [ ] **Step 9.1：准备 3 张真实菜单图**

至少包含：
- 一张**有原编号**的菜单（理想：印尼/泰国餐厅，1./2./3. 或 #5/#7 编排）
- 一张**无原编号**的菜单（家庭式餐馆手写菜单）
- 一张**多语言**菜单（如中文 + 英文双语，验证 original_name 仍保留外文部分）

把图片放在本地任意路径，例如 `~/Pictures/menu-test-1.jpg`。

- [ ] **Step 9.2：手动跑 ai_engine 单菜单回归**

```bash
.venv/bin/python ai_engine.py ~/Pictures/menu-test-1.jpg "peanut, shrimp"
```

预期输出：Pydantic MenuReport 的 JSON 表示（因为 main 函数 print 返回值）。

检查 JSON 内容：
- [ ] `dishes` 数组非空且条目合理
- [ ] 至少一道菜的 `original_number` 不为 null（如菜单有编号）
- [ ] `original_name` 是原文菜名（外文）
- [ ] `translated_name` 是中文
- [ ] `safety` 是 `safe` / `caution` / `unsafe` 之一
- [ ] 3 道菜有 `is_top_pick: true`
- [ ] `top3_reasons` 数组长度 = 3

> ⚠️ 如果 `ai_engine.py` 的 `__main__` 块还在用旧的 `print(report)`（report 是字符串），需要先把它改成：
> ```python
> result = asyncio.run(analyze_menu_with_allergens(img, allergens))
> if isinstance(result, str):
>     print(result)
> else:
>     print(result.model_dump_json(indent=2))
> ```
> 这是 Task 4 应已完成的修改，若未做，作为本步骤的 sub-fix 完成。

- [ ] **Step 9.3：端到端 webhook 模拟回归**

启动本地服务：

```bash
.venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
```

另开终端，模拟 Twilio webhook：

```bash
# 把 menu 图片放到一个 HTTP 可达 URL（例如 imgur 临时上传或 localhost 静态服务）
# 这里假设你已有公开 URL: $MENU_URL

curl -X POST http://localhost:8000/webhook \
  -d "From=whatsapp:+8613800000999" \
  -d "NumMedia=1" \
  -d "MediaUrl0=$MENU_URL"
```

> 由于 Twilio 媒体下载需要 BasicAuth，本步骤实际更适合用 ngrok + 真实 WhatsApp 联调。如果只是验证文本路径，可以：

```bash
# 新用户首发文本：应返回详细 tips
curl -X POST http://localhost:8000/webhook -d "From=whatsapp:+8613800000999" -d "Body=hi" -d "NumMedia=0"

# 模拟已有 menu_context 后试 tell：直接通过 Python 注入也行
```

或：用 ngrok 暴露本地 8000 端口，配置 Twilio sandbox 指向 ngrok URL，用真手机 WhatsApp 发：

1. 发文字 "hi" → 应收到 welcome + 详细 6 条 tips
2. 发一张真实菜单图 → 应收到 schema 化报告（含 #N 原编号、原文菜名加粗、属性标签）
3. 发 "tell 1" → 应收到该菜的 5 段背景介绍

- [ ] **Step 9.4：把测试结论记到 progress 笔记**

把回归结果（图片样本、命中/未命中点、Gemini 输出截图）追加到 `docs/04-progress/` 下的合适笔记。可以新建 `docs/04-progress/onboarding-tips-menu-schema-rollout.md`。

> 这一步不强制提交（progress 文档同样在 .gitignore_global 中）。如果用户希望提交，使用 `git add -f` 同 spec 一样。

- [ ] **Step 9.5：把 plan 标记为完成**

```bash
# 在 plan 文档里把所有 checkbox 改为 [x]，或在最后追加完成标记
# 不需要单独 commit（plan 也在 ignore 中）
```

---

## 全量验证 & 收尾

- [ ] **F1：跑全量测试**

```bash
.venv/bin/pytest verify_bot.py -v --tb=short
```

预期：所有测试通过（旧测试不退化 + 本 plan 新增测试全部通过）。

- [ ] **F2：检查 commit 历史**

```bash
rtk git log --oneline -20
```

预期：本次 plan 产生约 **17 个 commit**（9 Task × 平均 2 commit + Task 8 拆 4 commit + 个别 sub-commit）。每个 commit 仅触一个文件，message 中英双语，conventional commits 前缀正确。

- [ ] **F3：（可选）push 到 origin**

```bash
rtk git push
```

> 仅在用户明确确认时执行。push 是不可逆操作（虽然这是 feature branch），按用户全局规范"不要主动 push"。

---

## 实施全景（一图概览）

| Task | 主文件 | 测试 commit | 实现 commit(s) | 跑测命令 |
|---|---|---|---|---|
| 1 | i18n.py | 1 | 1 | `pytest verify_bot.py -k "i18n or photo_tips or dish_list_legend"` |
| 2 | ai_engine.py（schema 部分）| 1 | 1 | `pytest verify_bot.py -k "schema or dish_attribute"` |
| 3 | renderer.py（新建）| 1 | 1 | `pytest verify_bot.py -k "renderer"` |
| 4 | ai_engine.py（response_schema）| 1 | 1 | `pytest verify_bot.py -k "analyze_menu"` |
| 5 | menu_service.py | 1 | 1 | `pytest verify_bot.py -k "analyze_and_reply or extract_dish_names_removed or order"` |
| 6 | main.py（order 适配）| 0 | 1 | （依赖 Task 5 测试，本身无新增）|
| 7 | main.py（onboarding 分支）| 1 | 1 | `pytest verify_bot.py -k "new_user or returning_user"` |
| 8 | 4 文件 | 1 | 3 | `pytest verify_bot.py -k "tell or dish_lore"` |
| 9 | 无（手动回归）| - | - | 真菜单 + WhatsApp 联调 |
| **合计** | - | **7** | **10** | - |

约 17 个 commit。每个 commit 都通过 TDD 红绿循环验证，回退安全。

---

## 风险点（与 spec §8 呼应）

- **Gemini schema 偏移**：实测中可能出现字段缺失或类型错位。Pydantic `default=...` 已大量预置；若仍频繁失败，回退策略见 spec §8。
- **TestClient BackgroundTasks 时序**：Task 7 的 onboarding-before-analyze 顺序断言依赖 TestClient 同步运行 background。如果异步 fixture 配置不同导致顺序乱，需要把测试改成断言 "在某段时间内 onboarding 被调用过 + analyze 也被调用过" 两个独立断言而非顺序断言。
- **`tell N` 没有额度保护**：spec 已论证隐性约束。如果观察到生产环境异常 token 消耗，可临时为 tell N 加 5-min 速率限制，但目前 YAGNI。
- **30 语言翻译质量不一**：附录 A 的翻译已用 LLM 完成，但 ar/he/hi 等语言精度可能有瑕疵。第一周观察用户反馈后局部修订。

---

## Self-Review Checklist（plan 作者自查）

- [x] Spec §1（onboarding & tips）→ Task 1 (i18n) + Task 7 (main.py 分支)
- [x] Spec §2（菜单 schema）→ Task 2 (Pydantic) + Task 3 (renderer) + Task 4 (ai_engine) + Task 5 (menu_service) + Task 6 (main.py order)
- [x] Spec §3（tell N）→ Task 1 (i18n keys) + Task 8 (dish_lore + menu_service + main.py)
- [x] Spec §4（emoji/标签体系）→ 在 Task 2 schema 定义 + Task 3 renderer 输出
- [x] Spec §5（menu_context 升级）→ Task 5 + Task 6
- [x] Spec §6 影响文件清单 → 全部对应到 Task
- [x] Spec §7 测试覆盖 → 11 集成 + renderer 单测 + 3 张真实图回归 全部对应到 Task 1-9
- [x] Spec §9 实现顺序（7 步）→ Task 1=Step1, Task 2-4=Step2-3, Task 5-6=Step4, Task 7=Step5, Task 8=Step6, Task 9=Step7
- [x] 无 TBD / TODO / 占位代码块
- [x] 类型一致：`Dish.safety` 在所有 Task 中都是 `DishSafety` enum；`menu_context` 值在 Task 5+ 后都是 `list[dict]`；`render_menu_report(report, lang)` 签名一致
- [x] 一文件一提交规则在每个 Task 内严格执行（Task 8 拆 4 commit；Task 6 仅 1 commit 因无测试新增）
- [x] commit message 中英双语 + Co-Authored-By
