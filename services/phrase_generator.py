"""点餐话术生成器。"""


def generate_ordering_phrases(
    dish_names: list[str],
    allergens: str | None,
    destination_lang: str,
    user_lang: str,
) -> str:
    """为菜品列表生成点餐话术。

    Args:
        dish_names: 菜品本地名称列表。
        allergens: 用户过敏原列表（逗号分隔）。
        destination_lang: 目标语言代码。
        user_lang: 用户界面语言代码。

    Returns:
        生成的点餐话术文本。
    """
    # MVP 阶段：返回简单模板话术
    phrases = []
    for name in dish_names:
        phrase = f"我想点 {name}，请问里面有 {allergens or '过敏原'} 吗？"
        if destination_lang != "zh":
            phrase = f"I'd like to order {name}. Does it contain {allergens or 'allergens'}?"
        phrases.append(phrase)
    return "\n".join(phrases)
