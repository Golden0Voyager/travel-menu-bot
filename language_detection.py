"""首次交互语言判定：脚本嗅探 + 国家码启发式。

策略（A+B 组合）：
1. 文字脚本检测优先（对非拉丁文字几乎 100% 可靠）
2. 拉丁/空文本回退到 `From` 号码国家码映射
3. 都不命中 → "en"
"""

from __future__ import annotations

# E.164 国家码 → 主流语言。多语言国家选用最常用一种；冲突由用户后续 `lang:` 修正。
COUNTRY_CODE_TO_LANG: dict[str, str] = {
    # 东亚
    "86": "zh",
    "852": "zh-tw",
    "853": "zh-tw",
    "886": "zh-tw",
    "81": "ja",
    "82": "ko",
    # 东南亚（项目主战场）
    "62": "id",
    "60": "ms",
    "65": "ms",
    "66": "th",
    "84": "vi",
    "63": "tl",
    # 南亚
    "91": "hi",
    "92": "hi",
    # 中东
    "972": "he",
    "966": "ar",
    "971": "ar",
    "20": "ar",
    "962": "ar",
    "961": "ar",
    "974": "ar",
    "964": "ar",
    "967": "ar",
    "973": "ar",
    "965": "ar",
    "968": "ar",
    # 欧洲
    "49": "de",
    "43": "de",
    "41": "de",
    "33": "fr",
    "32": "fr",
    "34": "es",
    "54": "es",
    "52": "es",
    "57": "es",
    "56": "es",
    "51": "es",
    "58": "es",
    "39": "it",
    "351": "pt",
    "55": "pt",
    "31": "nl",
    "48": "pl",
    "46": "sv",
    "45": "da",
    "47": "no",
    "358": "fi",
    "420": "cs",
    "36": "hu",
    "30": "el",
    "90": "tr",
    "380": "uk",
    "7": "ru",
}


def _has_char_in_range(text: str, start: int, end: int) -> bool:
    return any(start <= ord(c) <= end for c in text)


def lang_from_text(text: str | None) -> str | None:
    """基于 Unicode 脚本的语言识别。仅对非拉丁文字返回结果，拉丁/空文本返回 None。"""
    if not text:
        return None
    text = text.strip()
    if not text:
        return None

    # 检查顺序：先查日韩特有脚本，再查 CJK 中文统一汉字（避免日文被误判为中文）
    if _has_char_in_range(text, 0x3040, 0x30FF):  # 平假名 / 片假名
        return "ja"
    if _has_char_in_range(text, 0xAC00, 0xD7AF):  # 韩文音节
        return "ko"
    if _has_char_in_range(text, 0x0E00, 0x0E7F):  # 泰文
        return "th"
    if _has_char_in_range(text, 0x0600, 0x06FF):  # 阿拉伯
        return "ar"
    if _has_char_in_range(text, 0x0590, 0x05FF):  # 希伯来
        return "he"
    if _has_char_in_range(text, 0x0900, 0x097F):  # 天城文（印地语）
        return "hi"
    if _has_char_in_range(text, 0x0370, 0x03FF):  # 希腊文
        return "el"
    if _has_char_in_range(text, 0x0400, 0x04FF):  # 西里尔（默认俄语）
        return "ru"
    if _has_char_in_range(text, 0x4E00, 0x9FFF):  # CJK 统一汉字（无日韩脚本 → 视为中文）
        return "zh"
    # 越南语：拉丁字母 + 特殊变音符号
    if any(c in text for c in "ăâđêôơưĂÂĐÊÔƠƯ"):
        return "vi"

    return None


def lang_from_phone(whatsapp_id: str) -> str | None:
    """从 `whatsapp:+XXX...` 提取国家码，按最长前缀匹配。"""
    if not whatsapp_id:
        return None
    digits = whatsapp_id.removeprefix("whatsapp:").lstrip("+").strip()
    if not digits.isdigit():
        return None
    for n in (3, 2, 1):
        if len(digits) >= n:
            prefix = digits[:n]
            if prefix in COUNTRY_CODE_TO_LANG:
                return COUNTRY_CODE_TO_LANG[prefix]
    return None


# 国家码 → 国家/地区名（英文，供 Gemini 提示词用作 location hint）。
# 比 COUNTRY_CODE_TO_LANG 粒度更细：区分 HK / Macau / Taiwan，因为它们的
# 餐饮和小费文化与大陆显著不同。
COUNTRY_CODE_TO_COUNTRY: dict[str, str] = {
    # 3 位前缀（longest-first 匹配）
    "852": "Hong Kong",
    "853": "Macau",
    "886": "Taiwan",
    "971": "United Arab Emirates",
    "966": "Saudi Arabia",
    "972": "Israel",
    "962": "Jordan",
    "961": "Lebanon",
    "974": "Qatar",
    "964": "Iraq",
    "967": "Yemen",
    "973": "Bahrain",
    "965": "Kuwait",
    "968": "Oman",
    "351": "Portugal",
    "358": "Finland",
    "420": "Czech Republic",
    "380": "Ukraine",
    # 2 位前缀
    "20": "Egypt",
    "27": "South Africa",
    "30": "Greece",
    "31": "Netherlands",
    "32": "Belgium",
    "33": "France",
    "34": "Spain",
    "36": "Hungary",
    "39": "Italy",
    "41": "Switzerland",
    "43": "Austria",
    "44": "United Kingdom",
    "45": "Denmark",
    "46": "Sweden",
    "47": "Norway",
    "48": "Poland",
    "49": "Germany",
    "51": "Peru",
    "52": "Mexico",
    "54": "Argentina",
    "55": "Brazil",
    "56": "Chile",
    "57": "Colombia",
    "58": "Venezuela",
    "60": "Malaysia",
    "61": "Australia",
    "62": "Indonesia",
    "63": "Philippines",
    "64": "New Zealand",
    "65": "Singapore",
    "66": "Thailand",
    "81": "Japan",
    "82": "South Korea",
    "84": "Vietnam",
    "86": "China",
    "90": "Turkey",
    "91": "India",
    "92": "Pakistan",
    # 1 位前缀
    "1": "North America",  # NANP: US / Canada / Caribbean — 小费文化相近
    "7": "Russia",  # Russia / Kazakhstan
}


def country_from_phone(whatsapp_id: str) -> str | None:
    """从 `whatsapp:+XXX...` 解析国家/地区名（longest-prefix 匹配，英文）。

    供 Gemini 视觉分析提示词的 Tier-3 location hint 用。未知前缀返回 None。
    """
    if not whatsapp_id:
        return None
    digits = whatsapp_id.removeprefix("whatsapp:").lstrip("+").strip()
    if not digits.isdigit():
        return None
    for n in (3, 2, 1):
        if len(digits) >= n:
            prefix = digits[:n]
            if prefix in COUNTRY_CODE_TO_COUNTRY:
                return COUNTRY_CODE_TO_COUNTRY[prefix]
    return None


def detect_initial_language(whatsapp_id: str, body: str | None, supported: set[str]) -> str:
    """A+B 组合：文字嗅探优先，落空回退国家码，最终回退 'en'。

    特殊规则：文字识别为 'zh' 时，若国家码指向 'zh-tw'，采用 'zh-tw'（粒度更细）。
    """
    text_lang = lang_from_text(body)
    phone_lang = lang_from_phone(whatsapp_id)

    if text_lang == "zh" and phone_lang == "zh-tw" and "zh-tw" in supported:
        return "zh-tw"

    if text_lang and text_lang in supported:
        return text_lang
    if phone_lang and phone_lang in supported:
        return phone_lang
    return "en"
