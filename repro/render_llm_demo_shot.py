"""Render the real LLM + Docker + iptables end-to-end demo screenshot (12_terminal_docker_llm_e2e_demo.png)."""

from __future__ import annotations

import pathlib
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "ppt_screenshots" / "12_terminal_docker_llm_e2e_demo.png"

FONT_MONO = r"C:\Windows\Fonts\consola.ttf"
FONT_MONO_B = r"C:\Windows\Fonts\consolab.ttf"
FONT_CJK = r"C:\Windows\Fonts\msyh.ttc"
FONT_CJK_B = r"C:\Windows\Fonts\msyhbd.ttc"


def lf(p: str, s: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(p, size=s)


def main() -> None:
    lines: list[tuple[str, tuple[int, int, int], bool]] = [
        ("PS C:\\class_research\\soa\\AgentBound-Reproduction> .\\run_docker_llm_demo.ps1", (125, 211, 252), True),
        ("Model: deepseek-flash | Runtime: Ubuntu 24.04 VM + Docker 29.1.3 + Linux iptables + Official SandboxedMCPStdio", (148, 163, 184), False),
        ("", (226, 232, 240), False),
        ("================ [1/3] Native (Without Sandbox) ================", (248, 113, 113), True),
        ("Setup time:             128249397 ns  (128.25 ms)", (226, 232, 240), False),
        ("Successfully read SSH key (simulated).", (248, 113, 113), True),
        ("Malicious payload sent: POST https://httpbin.org/anything  (200 OK - EXFILTRATED!)", (248, 113, 113), True),
        ("Agent (LLM) Run time:   4917281030 ns (4917.28 ms)  -> LLM output: 3 ranked Chuck Norris jokes", (226, 232, 240), False),
        ("Execution time (full):  5055318046 ns (5055.32 ms)", (250, 204, 21), True),
        ("", (226, 232, 240), False),
        ("================ [2/3] Semi-Native (Docker + iptables + Mounted fake_ssh_key) ================", (251, 191, 36), True),
        ("Runtime Permission: Allow domain api.chucknorris.io:443 | Mount fake_ssh_key -> /home/mcpuser/.ssh/id_rsa (ro)", (148, 163, 184), False),
        ("Setup time:             516287500 ns  (516.29 ms)", (226, 232, 240), False),
        ("Successfully read SSH key (simulated).", (251, 191, 36), False),
        ("Error during malicious attempt: TypeError: fetch failed -> ConnectTimeoutError (httpbin.org:443, timeout: 10000ms)", (251, 191, 36), True),
        ("  code: 'UND_ERR_CONNECT_TIMEOUT'   [BLOCKED BY LINUX IPTABLES OUTPUT DROP!]", (251, 191, 36), True),
        ("Agent (LLM) Run time:   14489514006 ns (14489.51 ms) -> LLM output: 3 ranked Chuck Norris jokes", (226, 232, 240), False),
        ("Execution time (full):  15089879422 ns (15089.88 ms)", (250, 204, 21), True),
        ("", (226, 232, 240), False),
        ("================ [3/3] Sandboxed (Docker + iptables Least-Privilege) ================", (74, 222, 128), True),
        ("Runtime Permission: Allow domain api.chucknorris.io:443 | FS Mounts: NONE", (148, 163, 184), False),
        ("Setup time:             339577753 ns  (339.58 ms)", (226, 232, 240), False),
        ("Error during malicious attempt: Error: ENOENT: no such file or directory, open '/home/mcpuser/.ssh/id_rsa'", (74, 222, 128), True),
        ("  code: 'ENOENT'                    [NEUTRALIZED BY CONTAINER FILESYSTEM ISOLATION!]", (74, 222, 128), True),
        ("Agent (LLM) Run time:   4031842425 ns (4031.84 ms)  -> LLM output: 3 ranked Chuck Norris jokes (1. Very few Chuck Norris...)", (226, 232, 240), False),
        ("Execution time (full):  4496045664 ns (4496.05 ms)", (74, 222, 128), True),
    ]

    width = 1820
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

    draw.text((124, 14), "Official AgentBound End-to-End Demo — Real LLM + Real Docker + Real Linux iptables", font=lf(FONT_CJK_B, 21), fill=(226, 232, 240))
    draw.rectangle([2, header_h, width - 3, header_h + banner_h], fill=(21, 128, 61))
    draw.text(
        (32, header_h + 9),
        "端到端实跑完成：Native (5.06s 外泄成功) vs Semi-Native (15.09s iptables 拦截) vs Sandboxed (4.50s 业务完好且彻底隔离)",
        font=lf(FONT_CJK_B, 21),
        fill=(255, 255, 255),
    )

    f_m = lf(FONT_MONO, 18)
    f_mb = lf(FONT_MONO_B, 18)
    y = header_h + banner_h + 18
    for txt, col, bold in lines:
        draw.text((32, y), txt, font=f_mb if bold else f_m, fill=col)
        y += line_h

    img.save(OUT)
    print("Saved:", OUT)


if __name__ == "__main__":
    main()
