"""共享核心逻辑：限额检查、AI 调用、汇率查询的公共包装。

供 whatsapp_service 与 mobile_service 共同使用，避免代码重复。
Phase 3 新增：分析结果持久化（menu_sessions + menu_dishes）。
"""
import logging

from ai_engine import ImageType, VisualReport
from database import create_menu_dish, create_menu_session

logger = logging.getLogger(__name__)


def persist_analysis_result(
    user_id: int,
    visual_report: VisualReport | None,
    result_text: str,
) -> int | None:
    """将 AI 分析结果持久化到 menu_sessions + menu_dishes。

    仅 image_type=MENU 时展开写入菜品明细；其他类型只写 session 主记录。
    返回 session_id；失败时记录 warning 并返回 None，不抛异常。
    """
    try:
        image_type = visual_report.image_type.value if visual_report else "unknown"
        report_json = visual_report.model_dump_json() if visual_report else None

        session_id = create_menu_session(
            user_id=user_id,
            image_type=image_type,
            status="completed",
            result_text=result_text,
            report_json=report_json,
        )

        if (
            visual_report
            and visual_report.image_type == ImageType.MENU
            and visual_report.menu_report is not None
        ):
            for dish in visual_report.menu_report.dishes:
                create_menu_dish(
                    session_id=session_id,
                    seq=dish.seq,
                    original_number=dish.original_number,
                    original_name=dish.original_name,
                    translated_name=dish.translated_name,
                    safety=dish.safety.value,
                    attributes=",".join(a.value for a in dish.attributes) if dish.attributes else None,
                    allergens=",".join(a.value for a in dish.allergens) if dish.allergens else None,
                )

        return session_id
    except Exception:
        logger.exception("persist analysis result failed user_id=%s", user_id)
        return None
