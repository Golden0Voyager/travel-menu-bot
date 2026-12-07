"""离线识图评测 harness：默认 mock 干跑，--live 才调用真实 Gemini（仅免费额度）。

样本是自生成的合成菜单图（泰文+RTGS+英文+价格），期望值在样本 JSON 中登记。
评分维度：菜名识别率、过敏原召回（漏报隐藏过敏原记严重失败）、结构化解析成功率、时延。
live 模式必须显式传 --live，且环境中须有 GEMINI_API_KEY；本脚本不读取 .env 文件。
"""

import argparse
import asyncio
import json
import os
import statistics
import sys
import time
from pathlib import Path
from typing import Any

# 允许以脚本方式运行时导入仓库根模块（ai_engine 等）
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _norm_name(name: str) -> str:
    return "".join(str(name).lower().replace("-", " ").split())


def _name_tokens(name: str) -> set[str]:
    cleaned = str(name).lower()
    for ch in ".,()[]/|:;'\"":
        cleaned = cleaned.replace(ch, " ")
    return {tok for tok in cleaned.split() if tok}


def _names_match(left: str, right: str) -> bool:
    """对齐菜名：容忍本地名/中文译名附加、轻微前缀差异，拒绝单字泛化误配。"""
    a, b = _norm_name(left), _norm_name(right)
    if not a or not b:
        return False
    if a == b:
        return True
    shorter, longer = sorted((a, b), key=len)
    if len(shorter) >= 5 and shorter in longer:
        return True
    at, bt = _name_tokens(left), _name_tokens(right)
    if not at or not bt:
        return False
    small, big = sorted((at, bt), key=len)
    return len(small) >= 2 and small <= big


def _norm_allergen(a: str) -> str:
    mapping = {"wheat": "gluten", "milk": "dairy", "tree nut": "tree_nut", "tree_nut": "tree_nut"}
    key = str(a).strip().lower()
    return mapping.get(key, key.replace(" ", "_"))


def score_report(expected: dict[str, Any], actual: dict[str, Any] | None) -> dict[str, Any]:
    """按菜名对齐期望与实际，计算识别率与过敏原召回。actual=None 视为解析失败。"""
    exp_dishes = expected.get("dishes", [])
    if actual is None or not isinstance(actual, dict):
        return {
            "parse_ok": False,
            "name_recall": 0.0,
            "allergen_recall": 0.0,
            "hidden_miss": bool(any(d.get("allergens") for d in exp_dishes)),
            "expected_count": len(exp_dishes),
            "matched_count": 0,
            "missed_allergens": sorted({a for d in exp_dishes for a in d.get("allergens", [])}),
        }
    act_dishes = [
        d
        for d in actual.get("dishes", [])
        if d.get("original_name") or d.get("translated_name")
    ]
    matched = 0
    total_allergens = 0
    hit_allergens = 0
    missed: list[str] = []
    hidden_miss = False
    used: set[int] = set()

    def _find_actual(exp: dict[str, Any]) -> dict[str, Any] | None:
        exp_names = [exp.get("original_name", ""), exp.get("translated_name", "")]
        for idx, dish in enumerate(act_dishes):
            if idx in used:
                continue
            for act_name in (dish.get("original_name", ""), dish.get("translated_name", "")):
                if any(_names_match(n, act_name) for n in exp_names if n):
                    used.add(idx)
                    return dish
        return None

    for exp in exp_dishes:
        exp_allergens = {_norm_allergen(a) for a in exp.get("allergens", [])}
        hidden = {_norm_allergen(a) for a in exp.get("hidden_allergens", exp_allergens)}
        total_allergens += len(exp_allergens)
        act = _find_actual(exp)
        if act is None:
            missed.extend(sorted(exp_allergens))
            if exp_allergens & hidden:
                hidden_miss = True
            continue
        matched += 1
        act_allergens = {_norm_allergen(a) for a in act.get("allergens", [])}
        hit = exp_allergens & act_allergens
        hit_allergens += len(hit)
        miss = exp_allergens - act_allergens
        missed.extend(sorted(miss))
        if miss & hidden:
            hidden_miss = True
    return {
        "parse_ok": True,
        "name_recall": matched / len(exp_dishes) if exp_dishes else 1.0,
        "allergen_recall": hit_allergens / total_allergens if total_allergens else 1.0,
        "hidden_miss": hidden_miss,
        "expected_count": len(exp_dishes),
        "matched_count": matched,
        "missed_allergens": sorted(set(missed)),
    }


def summarize(scores: list[dict[str, Any]]) -> dict[str, Any]:
    if not scores:
        return {"samples": 0, "parse_rate": 0.0, "name_recall": 0.0, "allergen_recall": 0.0, "hidden_miss_count": 0}
    lat = [s["latency_s"] for s in scores if s.get("latency_s") is not None]
    return {
        "samples": len(scores),
        "parse_rate": sum(1 for s in scores if s["parse_ok"]) / len(scores),
        "name_recall": statistics.mean(s["name_recall"] for s in scores),
        "allergen_recall": statistics.mean(s["allergen_recall"] for s in scores),
        "hidden_miss_count": sum(1 for s in scores if s["hidden_miss"]),
        "avg_latency_s": round(statistics.mean(lat), 3) if lat else None,
    }


def mock_analyze(sample: dict[str, Any]) -> dict[str, Any]:
    """确定性假分析器：只报每道菜第一个过敏原，用于离线复现隐藏过敏原漏报。"""
    dishes = []
    for d in sample.get("expected", {}).get("dishes", []):
        allergens = list(d.get("allergens", []))[:1]
        dishes.append(
            {
                "original_name": d["original_name"],
                "translated_name": d.get("translated_name", ""),
                "allergens": allergens,
            }
        )
    return {"dishes": dishes}


def _find_thai_font(size: int):
    from PIL import ImageFont

    candidates = [
        "/System/Library/Fonts/Supplemental/Ayuthaya.ttf",
        "/System/Library/Fonts/Supplemental/Thonburi.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def make_sample_images(out_dir: Path, samples: list[dict[str, Any]]) -> list[Path]:
    """把样本期望菜名渲染成菜单照片（自生成，不含真实用户照片）。"""
    from PIL import Image, ImageDraw

    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for sample in samples:
        lines = [sample.get("title", "Thai Menu")]
        for d in sample["expected"]["dishes"]:
            lines.append(f"{d.get('seq', '')}. {d['original_name']}  {d.get('price', '')}")
            if d.get("name_local"):
                lines.append(f"    {d['name_local']}")
        img = Image.new("RGB", (1600, 260 + 120 * len(lines)), "white")
        draw = ImageDraw.Draw(img)
        font = _find_thai_font(56)
        small = _find_thai_font(46)
        y = 30
        for i, line in enumerate(lines):
            draw.text((40, y), line, fill="black", font=font if i == 0 else small)
            y += 64 if i == 0 else 52
        path = out_dir / f"{sample['id']}.png"
        img.save(path)
        written.append(path)
    return written


def default_samples() -> list[dict[str, Any]]:
    return [
        {
            "id": "bangkok-noodles",
            "title": "Bangkok Noodles",
            "expected": {
                "dishes": [
                    {
                        "seq": 1,
                        "original_name": "Pad See Ew",
                        "name_local": "ผัดซีอิ๊ว",
                        "translated_name": "泰式炒宽粉",
                        "allergens": ["Soy", "Egg", "Fish"],
                        "hidden_allergens": ["Fish"],
                        "price": "80 THB",
                    },
                    {
                        "seq": 2,
                        "original_name": "Boat Noodles",
                        "name_local": "ก๋วยเตี๋ยวเรือ",
                        "translated_name": "船面",
                        "allergens": ["Shellfish", "Fish", "Soy"],
                        "hidden_allergens": ["Shellfish", "Fish"],
                        "price": "60 THB",
                    },
                ]
            },
        },
        {
            "id": "southern-curry",
            "title": "Southern Curry",
            "expected": {
                "dishes": [
                    {
                        "seq": 1,
                        "original_name": "Gaeng Tai Pla",
                        "name_local": "แกงไตปลา",
                        "translated_name": "南方鱼杂咖喱",
                        "allergens": ["Fish", "Shellfish"],
                        "hidden_allergens": ["Fish", "Shellfish"],
                        "price": "120 THB",
                    },
                    {
                        "seq": 2,
                        "original_name": "Som Tum",
                        "name_local": "ส้มตำ",
                        "translated_name": "青木瓜沙拉",
                        "allergens": ["Peanut", "Fish", "Shellfish"],
                        "hidden_allergens": ["Shellfish"],
                        "price": "70 THB",
                    },
                ]
            },
        },
        {
            "id": "phuket-seafood",
            "title": "Phuket Seafood",
            "expected": {
                "dishes": [
                    {
                        "seq": 1,
                        "original_name": "Tom Yum Goong",
                        "name_local": "ต้มยำกุ้ง",
                        "translated_name": "冬阴功虾汤",
                        "allergens": ["Shellfish", "Fish"],
                        "hidden_allergens": ["Shellfish", "Fish"],
                        "price": "150 THB",
                    },
                    {
                        "seq": 2,
                        "original_name": "Pad Thai",
                        "name_local": "ผัดไทย",
                        "translated_name": "泰式炒河粉",
                        "allergens": ["Peanut", "Egg", "Shellfish", "Fish"],
                        "hidden_allergens": ["Peanut", "Fish"],
                        "price": "90 THB",
                    },
                ]
            },
        },
        {
            "id": "chiang-mai-kitchen",
            "title": "Chiang Mai Kitchen",
            "expected": {
                "dishes": [
                    {
                        "seq": 1,
                        "original_name": "Khao Soi",
                        "name_local": "ข้าวซอย",
                        "translated_name": "清迈咖喱面",
                        "allergens": ["Egg", "Peanut", "Fish"],
                        "hidden_allergens": ["Peanut", "Fish"],
                        "price": "90 THB",
                    },
                    {
                        "seq": 2,
                        "original_name": "Green Curry",
                        "name_local": "แกงเขียวหวาน",
                        "translated_name": "泰式绿咖喱",
                        "allergens": ["Fish", "Shellfish"],
                        "hidden_allergens": ["Shellfish"],
                        "price": "110 THB",
                    },
                ]
            },
        },
    ]


async def _live_one(sample: dict[str, Any], image_path: Path, model: str, max_dim: int) -> dict[str, Any]:
    import ai_engine

    started = time.perf_counter()
    result = await ai_engine.analyze_menu_with_allergens(
        image_bytes=image_path.read_bytes(),
        allergens="peanut, shellfish",
        target_lang="zh",
        model=model,
        max_dim=max_dim,
        grounding_context=None,
    )
    latency = round(time.perf_counter() - started, 3)
    if isinstance(result, str):
        return {"parse_ok": False, "raw": result[:200], "latency_s": latency}
    payload = result.model_dump(mode="json")
    scored = score_report(sample["expected"], payload)
    scored["latency_s"] = latency
    return scored


async def run_live(samples: list[dict[str, Any]], models: list[str], max_dim: int, image_dir: Path) -> dict[str, Any]:
    report: dict[str, Any] = {}
    for model in models:
        scores = []
        for sample in samples:
            image_path = image_dir / f"{sample['id']}.png"
            if not image_path.exists():
                scores.append({"parse_ok": False, "name_recall": 0.0, "allergen_recall": 0.0, "hidden_miss": True, "latency_s": None, "error": f"missing image {image_path}"})
                continue
            scores.append(await _live_one(sample, image_path, model, max_dim))
        report[f"{model}|{max_dim}px"] = {"summary": summarize(scores), "scores": scores}
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Thai menu vision eval (mock default; --live uses free quota only)")
    parser.add_argument("--live", action="store_true", help="调用真实 Gemini（仅当环境有 GEMINI_API_KEY 且用免费额度）")
    parser.add_argument("--models", default="", help="逗号分隔的候选模型 ID（live 时必填，来自官方文档核实）")
    parser.add_argument("--max-dim", type=int, default=1024)
    parser.add_argument("--limit", type=int, default=0, help="样本上限，0=全部（live 时建议 <=30）")
    parser.add_argument("--make-samples", action="store_true", help="生成合成菜单图片后退出")
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    samples = default_samples()
    if args.limit:
        samples = samples[: args.limit]
    image_dir = Path(__file__).resolve().parent / "eval_samples"

    if args.make_samples:
        written = make_sample_images(image_dir, samples)
        print(f"wrote {len(written)} sample images to {image_dir}")
        return 0

    if not args.live:
        scores = []
        for sample in samples:
            started = time.perf_counter()
            scored = score_report(sample["expected"], mock_analyze(sample))
            scored["latency_s"] = round(time.perf_counter() - started, 6)
            scored["sample_id"] = sample["id"]
            scores.append(scored)
        result = {"mode": "mock", "summary": summarize(scores), "scores": scores}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.out:
            Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return 0

    if not os.environ.get("GEMINI_API_KEY"):
        print("live refused: GEMINI_API_KEY not present in environment", file=sys.stderr)
        return 2
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    if not models:
        print("live refused: --models is required (verify against official Google docs first)", file=sys.stderr)
        return 2
    if len(models) > 3 or len(samples) > 30:
        print("live refused: at most 3 models and 30 samples", file=sys.stderr)
        return 2
    make_sample_images(image_dir, samples)
    result = {"mode": "live-free-quota", "max_dim": args.max_dim, "runs": asyncio.run(run_live(samples, models, args.max_dim, image_dir))}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.out:
        Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
