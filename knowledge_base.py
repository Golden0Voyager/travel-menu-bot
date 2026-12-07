"""菜谱知识库：JSON 加载 → SQLite；按菜名模糊匹配返回 grounding context。"""

import json
import logging
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from config import settings

logger = logging.getLogger(__name__)

_DEFAULT_DATA_PATH = Path(__file__).parent / "data" / "dishes.json"


@dataclass
class DishInfo:
    id: str
    name_local: str
    name_en: str
    name_zh: str
    aliases: list[str]
    region: str
    ingredients: list[str]
    allergens: list[str]
    allergens_conditional: list[str]
    is_halal: bool
    spice_level: int
    tourist_friendly: int
    notes: str

    def as_grounding_line(self) -> str:
        """转换为 prompt 中的 grounding context 一行。"""
        parts = [f"{self.name_local} ({self.name_en})"]
        if self.ingredients:
            parts.append(f"ingredients: {', '.join(self.ingredients)}")
        if self.allergens:
            parts.append(f"allergens: {', '.join(self.allergens)}")
        if self.allergens_conditional:
            parts.append(f"conditional allergens: {'; '.join(self.allergens_conditional)}")
        parts.append(f"halal: {'yes' if self.is_halal else 'no'}")
        parts.append(f"spice: {self.spice_level}/5")
        if self.notes:
            parts.append(f"notes: {self.notes}")
        return "- " + " | ".join(parts)


def load_knowledge_base(json_path: Path | None = None) -> int:
    """从 JSON 加载菜谱到 SQLite。返回导入条数。幂等（INSERT OR REPLACE）。"""
    path = json_path or _DEFAULT_DATA_PATH
    if not path.exists():
        logger.warning("knowledge base json not found: %s", path)
        return 0

    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    dishes = data.get("dishes", [])
    conn = sqlite3.connect(settings.db_path, isolation_level=None, timeout=5.0)
    try:
        conn.execute("BEGIN")
        for d in dishes:
            conn.execute(
                """
                INSERT OR REPLACE INTO dish_knowledge
                (id, name_local, name_en, name_zh, aliases, region, ingredients,
                 allergens, allergens_conditional, is_halal, spice_level,
                 tourist_friendly, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    d["id"],
                    d["name_local"],
                    d.get("name_en"),
                    d.get("name_zh"),
                    json.dumps(d.get("aliases", []), ensure_ascii=False),
                    d.get("region"),
                    json.dumps(d.get("ingredients", []), ensure_ascii=False),
                    json.dumps(d.get("allergens", []), ensure_ascii=False),
                    json.dumps(d.get("allergens_conditional", []), ensure_ascii=False),
                    1 if d.get("is_halal") else 0,
                    d.get("spice_level", 0),
                    d.get("tourist_friendly", 0),
                    d.get("notes"),
                ),
            )
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()

    logger.info("knowledge base loaded: %d dishes", len(dishes))
    return len(dishes)


def _tokenize(name: str) -> set[str]:
    """菜名分词：小写 + 拆分 + 去停用词。"""
    stopwords = {"goreng", "sauce", "the", "with", "and", "di", "dan"}
    tokens = {t for t in name.lower().replace("-", " ").split() if t and t not in stopwords}
    return tokens


def _normalize_compact(name: str) -> str:
    """去空格/连字符的小写串，用于泰文无词间空格的子串匹配（ผัดซีอิ๊วหมู ⊃ ผัดซีอิ๊ว）。"""
    return "".join(name.lower().replace("-", " ").split())


def _has_thai(text: str) -> bool:
    return any("ก" <= ch <= "๛" for ch in text)


def _row_to_dish(row: sqlite3.Row) -> DishInfo:
    return DishInfo(
        id=row["id"],
        name_local=row["name_local"],
        name_en=row["name_en"] or "",
        name_zh=row["name_zh"] or "",
        aliases=json.loads(row["aliases"] or "[]"),
        region=row["region"] or "",
        ingredients=json.loads(row["ingredients"] or "[]"),
        allergens=json.loads(row["allergens"] or "[]"),
        allergens_conditional=json.loads(row["allergens_conditional"] or "[]"),
        is_halal=bool(row["is_halal"]),
        spice_level=row["spice_level"] or 0,
        tourist_friendly=row["tourist_friendly"] or 0,
        notes=row["notes"] or "",
    )


def load_all_dishes() -> list[DishInfo]:
    """从 SQLite 读取所有菜。worker 启动时缓存一次即可。"""
    conn = sqlite3.connect(settings.db_path, isolation_level=None, timeout=5.0)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute("SELECT * FROM dish_knowledge").fetchall()
    finally:
        conn.close()
    return [_row_to_dish(r) for r in rows]


def find_matching_dishes(dish_names: list[str], limit_per_query: int = 3) -> list[DishInfo]:
    """对每个输入菜名查知识库，返回 token overlap 最高的 TOP N。去重合并。

    用于 worker 在调 Gemini 前做 grounding。
    """
    if not dish_names:
        return []

    conn = sqlite3.connect(settings.db_path, isolation_level=None, timeout=5.0)
    conn.row_factory = sqlite3.Row
    try:
        all_rows = conn.execute("SELECT * FROM dish_knowledge").fetchall()
    finally:
        conn.close()

    if not all_rows:
        return []

    # 为每道菜预算 token 集 + 紧凑名串（泰文子串匹配用）
    indexed: list[tuple[set[str], list[str], sqlite3.Row]] = []
    for row in all_rows:
        tokens = _tokenize(row["name_local"])
        tokens |= _tokenize(row["name_en"] or "")
        names = [row["name_local"], row["name_en"] or ""]
        for alias in json.loads(row["aliases"] or "[]"):
            tokens |= _tokenize(alias)
            names.append(alias)
        indexed.append((tokens, [_normalize_compact(n) for n in names if n], row))

    matched_ids: set[str] = set()
    results: list[DishInfo] = []

    for query in dish_names:
        q_tokens = _tokenize(query)
        if not q_tokens:
            continue

        scored = []
        q_compact = _normalize_compact(query)
        q_is_thai = _has_thai(query)
        for dish_tokens, dish_names, row in indexed:
            overlap = len(q_tokens & dish_tokens)
            substring_hit = q_is_thai and len(q_compact) >= 3 and any(c and (c in q_compact or q_compact in c) for c in dish_names)
            if overlap == 0 and not substring_hit:
                continue
            if not dish_tokens and not substring_hit:
                continue
            # Jaccard-ish score，偏向更短的候选（降低无关长菜名打高分）；泰文子串命中给保底分
            score = overlap / len(q_tokens | dish_tokens) if (q_tokens | dish_tokens) else 0.0
            if substring_hit:
                score = max(score, 0.5)
            scored.append((score, row))

        scored.sort(key=lambda x: x[0], reverse=True)
        for _, row in scored[:limit_per_query]:
            if row["id"] in matched_ids:
                continue
            matched_ids.add(row["id"])
            results.append(_row_to_dish(row))

    return results


def build_grounding_context(dishes: list[DishInfo]) -> str:
    """把匹配到的菜谱拼成 prompt 用的 grounding block。"""
    if not dishes:
        return ""
    lines = ["VERIFIED RECIPE KNOWLEDGE BASE (use these facts, do NOT contradict):"]
    for d in dishes:
        lines.append(d.as_grounding_line())
    return "\n".join(lines)


def _main_cli() -> None:
    from database import init_db
    from logging_conf import setup_logging

    setup_logging(settings.log_level)
    init_db()
    count = load_knowledge_base()
    print(f"loaded {count} dishes")
    matches = find_matching_dishes(["Nasi Goreng Ayam", "Rendang Padang", "Pad Thai"])
    for m in matches:
        print(m.as_grounding_line())


if __name__ == "__main__":  # pragma: no cover
    _main_cli()
