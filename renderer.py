"""把 ai_engine.MenuReport 渲染成 WhatsApp 友好的 markdown 文本。

WhatsApp 仅支持 *bold*、_italic_、`code`、~strike~ 四种 markdown，
不支持 # 标题。所有「区块标题」用 *bold* 模拟。
"""

from __future__ import annotations

import logging

from ai_engine import (
    BillReport,
    Dish,
    DishReport,
    DishSafety,
    ImageType,
    MenuReport,
    VisualReport,
)
from i18n import t

logger = logging.getLogger(__name__)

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

    # 推荐区块：仅当菜品多于 1 道 + 模型确实返回了推荐时才展示。
    # 单菜菜单推荐"唯一一道菜"对用户毫无信息量，硬挡。
    if report.top3_reasons and len(report.dishes) > 1:
        lines.append("")
        lines.append(f"*🏆 {t('top3_label', lang)}*")
        dish_by_seq = {d.seq: d for d in report.dishes}
        for r in report.top3_reasons:
            d = dish_by_seq.get(r.seq)
            if d:
                lines.append(f"{r.seq}. {d.translated_name} — {r.reason}")
            else:
                logger.warning("renderer dropped top3 ref to unknown seq=%s", r.seq)

    if report.cultural_note:
        lines.append("")
        lines.append(f"_{report.cultural_note}_")

    # legend / disclaimer 的 i18n 文案自带前导 \n / \n\n，直接拼接到主体后面，
    # 避免被 "\n".join 再叠一个 \n（会导致 \n\n\n 双空行视觉断裂）。
    # 末尾 append("") 让主体以 \n 结尾，配合 legend 的 \n 前导构成一个空行段落分隔。
    lines.append("")
    body = "\n".join(lines)
    return body + t("dish_list_legend", lang) + t("disclaimer", lang)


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
    if dish.allergens:
        names = ", ".join(a.value for a in dish.allergens)
        parts.append(f"_Contains: {names}_")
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


# ========== 全程陪餐：菜品照片 / 账单照片 / 视觉报告路由 ==========


def render_dish_report(report: DishReport, lang: str) -> str:
    """渲染单道菜的照片识别报告，结构：
    1. *🍽️ 菜品识别*（i18n 区块标题）
    2. *原文菜名* / 译文菜名
    3. 🥢 可见食材列表
    4. _Contains: Peanut, Shellfish_（如有过敏原）
    5. 📏 分量备注（如有）
    6. 🧼 卫生提示（如有）
    7. 一句话总评
    """
    lines: list[str] = [f"*🍽️ {t('dish_report_label', lang)}*", ""]

    name_parts: list[str] = []
    if report.original_name:
        name_parts.append(f"*{report.original_name}*")
    if report.translated_name:
        if name_parts:
            name_parts.append(f"/ {report.translated_name}")
        else:
            name_parts.append(f"*{report.translated_name}*")
    if name_parts:
        lines.append(" ".join(name_parts))
        lines.append("")

    if report.visible_ingredients:
        lines.append(f"🥢 _{', '.join(report.visible_ingredients)}_")

    if report.allergen_risks:
        names = ", ".join(a.value for a in report.allergen_risks)
        lines.append(f"⚠️ _Contains: {names}_")

    if report.portion_note:
        lines.append(f"📏 {report.portion_note}")

    if report.hygiene_caution:
        lines.append(f"🧼 _{report.hygiene_caution}_")

    lines.append("")
    lines.append(report.overall_assessment)

    lines.append("")
    body = "\n".join(lines)
    return body + t("disclaimer", lang)


def render_bill_report(report: BillReport, lang: str) -> str:
    """渲染账单照片识别报告，结构：
    1. *💰 账单分析*（i18n 区块标题）
    2. • Item — Price 列表
    3. Subtotal / Service / Tax 摘要行（如有）
    4. *Total: ...* 黑体放大，附折算
    5. 💡 _小费建议_
    6. ⚠️ *异常提醒* + bullet（如有）
    """
    lines: list[str] = [f"*💰 {t('bill_report_label', lang)}*", ""]

    for item in report.items:
        name = item.name or "?"
        lines.append(f"• {name} — {item.price}")
    if report.items:
        lines.append("")

    summary_added = False
    if report.subtotal:
        lines.append(f"Subtotal: {report.subtotal}")
        summary_added = True
    if report.service_charge:
        lines.append(f"Service: {report.service_charge}")
        summary_added = True
    if report.tax:
        lines.append(f"Tax: {report.tax}")
        summary_added = True
    if summary_added:
        lines.append("")

    total_line = f"*Total: {report.total}*"
    if report.total_converted:
        total_line += f"  ≈  *{report.total_converted}*"
    lines.append(total_line)
    lines.append("")

    lines.append(f"💡 _{report.tipping_advice}_")

    if report.anomaly_warnings:
        lines.append("")
        lines.append("⚠️ *Anomaly*")
        for w in report.anomaly_warnings:
            lines.append(f"• {w}")

    lines.append("")
    body = "\n".join(lines)
    return body + t("disclaimer", lang)


def render_visual_report(report: VisualReport, lang: str) -> str:
    """根据 image_type 分发到对应 renderer。

    UNKNOWN 时优先用 report.routing_note，缺省时 fallback 到 i18n unknown_image_hint。
    schema 与子报告不一致时（如 image_type=MENU 但 menu_report=None）也走 fallback。
    """
    if report.image_type == ImageType.MENU and report.menu_report is not None:
        return render_menu_report(report.menu_report, lang)
    if report.image_type == ImageType.DISH and report.dish_report is not None:
        return render_dish_report(report.dish_report, lang)
    if report.image_type == ImageType.BILL and report.bill_report is not None:
        return render_bill_report(report.bill_report, lang)
    # UNKNOWN or schema 不一致
    if report.routing_note:
        return report.routing_note
    return t("unknown_image_hint", lang)
