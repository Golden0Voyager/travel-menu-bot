"""菜品背景知识介绍生成器。"""


def generate_dish_lore(
    original_name: str,
    translated_name: str | None,
    target_language: str,
    allergen_list: str | None,
) -> str:
    """生成菜品背景介绍。

    Args:
        original_name: 菜品本地名称。
        translated_name: 翻译后的名称。
        target_language: 目标语言代码。
        allergen_list: 用户过敏原列表（逗号分隔）。

    Returns:
        菜品背景介绍文本。
    """
    # MVP 阶段：返回简单模板介绍
    name = translated_name or original_name
    lore = f"{name} 是一道当地经典菜品。"
    if target_language != "zh":
        lore = f"{name} is a local classic dish."
    if allergen_list:
        lore += f" 注意可能含有 {allergen_list}。"
    return lore
