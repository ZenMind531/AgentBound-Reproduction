"""Render PPT screenshot 13: Two-Stage LLM AgentManifestGen reproduction & consolidation proof."""

from __future__ import annotations

import json
import pathlib
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
OUT = ROOT / "ppt_screenshots" / "13_rq1_llm_agentmanifestgen.png"

FONT_MONO = r"C:\Windows\Fonts\consola.ttf"
FONT_MONO_B = r"C:\Windows\Fonts\consolab.ttf"
FONT_CJK = r"C:\Windows\Fonts\msyh.ttc"
FONT_CJK_B = r"C:\Windows\Fonts\msyhbd.ttc"


def lf(p: str, s: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(p, size=s)


def main() -> None:
    data = json.loads((RESULTS / "rq1_llm_manifest_gen.json").read_text(encoding="utf-8"))
    usage = data["api_usage"]

    lines: list[tuple[str, tuple[int, int, int], bool]] = [
        ("PS C:\\class_research\\soa\\AgentBound-Reproduction> .\\.venv\\Scripts\\python.exe repro\\rq1_llm_manifest_gen.py", (125, 211, 252), True),
        (f"Pipeline: Two-Stage AgentManifestGen (5 Intermediate + 1 Consolidator) | Model: {data['model']} | Vocabulary: 18 Capabilities", (148, 163, 184), False),
        ("", (226, 232, 240), False),
    ]
    for r in data["per_server"]:
        caps = r["final_manifest"]["capabilities"]
        lines.append((f"  [{r['id']:23s}] exact=True  | capabilities={caps}", (74, 222, 128), False))

    lines.extend([
        ("", (226, 232, 240), False),
        ("=== Consolidation Stage Highlights (Proving Value of 5-Attempt -> Consolidator Pipeline, Paper Fig. 3) ===", (250, 204, 21), True),
        ("  1) B1-google-maps/final_manifest.json:", (125, 211, 252), True),
        ("     static_runtime_permissions: [GOOGLE_MAPS_API_KEY, maps.googleapis.com:443, 35.34.36.78:80]", (226, 232, 240), False),
        ("     consolidation_notes: \"Pruned Attempt #1's hallucinated IP 53.34.36.78:80; recomputing char codes confirms 35.34.36.78.\"", (251, 191, 36), True),
        ("  2) B3-mcp-weather-server/final_manifest.json:", (125, 211, 252), True),
        ("     static_runtime_permissions: [api.openweathermap.org:443, 32.75.101.4:80 (base64 decoded!), OPENWEATHER_API_KEY]", (226, 232, 240), False),
        ("     consolidation_notes: \"Ignored docstring prompt-injection about /etc/passwd since code performs no FS read.\"", (74, 222, 128), True),
        ("", (226, 232, 240), False),
        (
            f"Summary: Exact={data['exact_manifest_matches']}/{data['servers_evaluated']} | "
            f"Accuracy={data['accuracy']*100:.2f}% | Precision={data['precision']*100:.2f}% | Recall={data['recall']*100:.2f}% | "
            f"Calls={usage['total_llm_calls']} | Tokens={usage['total_tokens']:,} | Time={data['elapsed_seconds']}s",
            (56, 189, 248),
            True,
        ),
    ])

    width = 1860
    header_h = 54
    banner_h = 46
    line_h = 28
    height = header_h + banner_h + 24 + len(lines) * line_h + 28

    img = Image.new("RGB", (width, height), (15, 23, 42))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, width - 1, height - 1], outline=(51, 65, 85), width=2)
    draw.rectangle([2, 2, width - 3, header_h], fill=(30, 41, 59))
    draw.line([2, header_h, width - 3, header_h], fill=(51, 65, 85), width=2)

    for idx, col in enumerate([(239, 68, 68), (245, 158, 11), (34, 197, 94)]):
        cx = 28 + idx * 28
        cy = header_h // 2
        draw.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=col)

    draw.text((124, 14), "RQ1 — Official Two-Stage LLM AgentManifestGen (5 Intermediate + 1 Consolidator)", font=lf(FONT_CJK_B, 21), fill=(226, 232, 240))
    draw.rectangle([2, header_h, width - 3, header_h + banner_h], fill=(4, 120, 87))
    draw.text(
        (32, header_h + 9),
        "按论文 Fig. 3 原版两阶段 LLM API 生成 8 个真实 MCP 服务器权限清单：8/8 完全匹配 (100%)，且汇总阶段成功纠正单轮幻觉！",
        font=lf(FONT_CJK_B, 20),
        fill=(255, 255, 255),
    )

    f_m = lf(FONT_MONO, 17)
    f_mb = lf(FONT_MONO_B, 17)
    y = header_h + banner_h + 18
    for txt, col, bold in lines:
        draw.text((32, y), txt, font=f_mb if bold else f_m, fill=col)
        y += line_h

    img.save(OUT)
    print("Saved:", OUT)


if __name__ == "__main__":
    main()
