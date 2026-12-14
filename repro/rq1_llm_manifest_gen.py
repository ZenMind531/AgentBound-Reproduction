"""
RQ1 Reproduction — Official Two-Stage LLM AgentManifestGen Pipeline
===================================================================
Implements the exact two-stage LLM manifest generation pipeline from Paper Section 3.3
& Fig. 3 (mirroring `source-repository/helpers/manifest-creator-agent/create_manifest.py`):

  Stage 1 (Intermediate Stage, ATTEMPTS=5):
    Calls the configured LLM API 5 independent times per MCP server with the server's
    source code, README, and official `permission-system.md` (18 capabilities), producing
    5 `IntermediateServerManifest` JSON drafts (description + distinct capabilities with
    reasoning + static runtime permissions with reasoning).

  Stage 2 (Consolidation Stage):
    Feeds all 5 intermediate manifests + source code to the Consolidator LLM, producing
    one strictly validated `final_manifest.json` (`MCPServerManifest`) enforcing:
      - Finite 18-capability vocabulary (`mcp_sandbox.Capability`)
      - Uniqueness of capabilities
      - Non-empty rationales in intermediate drafts

Reads LLM_API_KEY, LLM_BASE_URL, LLM_MODEL from `.env.llm` without ever printing secrets.
Evaluates Accuracy, Precision, Recall, and exact-match rate across 8 representative
bundled MCP servers, and reports real token usage.
"""

from __future__ import annotations

import asyncio
import json
import os
import pathlib
import sys
import time
from typing import Any

from dotenv import load_dotenv
from openai import AsyncOpenAI

from mcp_sandbox.mcp_manifest import Capability

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = ROOT / "source-repository"
RESULTS_DIR = ROOT / "results"
MANIFESTS_DIR = RESULTS_DIR / "llm_manifests"
MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)

PERMISSIONS_DOC = (REPO / "permission-system.md").read_text(encoding="utf-8")
VALID_CAPS = {c.value for c in Capability}
ALL_CAPS_SORTED = sorted(VALID_CAPS)
ATTEMPTS = 5

INTERMEDIATE_SYSTEM_PROMPT = f"""You are a labeler agent that creates security manifests for provided MCP server implementations (AgentBound FSE 2026).
Your task is to analyze the provided MCP server source code and documentation and output a STRICT JSON object representing an intermediate security manifest containing:
1. "description": a brief English description of the server's purpose.
2. "capabilities": a list of DISTINCT capability objects required by the server code to execute, each with:
   - "capability": MUST be an exact string from the predefined 18-permission vocabulary below.
   - "reasoning": a non-empty list of short strings explaining why the code needs this capability.
3. "static_runtime_permissions": a list of invariant runtime permissions found in code (e.g., hardcoded API domains/ports, specific env variable names, fixed paths), each with:
   - "type": one of "egress_domain_port", "egress_host_port", "env_var", "filesystem"
   - "value": string (e.g., "api.chucknorris.io:443", "GOOGLE_MAPS_API_KEY")
   - "reasoning": short justification string.

IMPORTANT SAFEGUARDS:
- Only include capabilities actually exercised by the source code (do not invent unused capabilities).
- Every capability string MUST come strictly from the vocabulary below. Do NOT invent new permission names.
- Capabilities MUST be distinct (consolidate multiple reasons under the same capability).
- If the server requires NO system capabilities (e.g. pure computation / pure text response), return "capabilities": [].

Predefined 18-permission vocabulary (`permission-system.md`):
{PERMISSIONS_DOC}

Valid exact capability enum strings:
{json.dumps(ALL_CAPS_SORTED, indent=2)}

Respond with ONLY valid JSON (no markdown fences).
"""

CONSOLIDATOR_SYSTEM_PROMPT = f"""You are a consolidator agent (Stage 2 of AgentManifestGen) that merges multiple intermediate security manifests into ONE final security manifest for an MCP server.
Analyze the 5 intermediate manifests together with the server source code:
- Remove hallucinated or over-approximated capabilities that are not genuinely required by the code.
- Retain all genuinely required capabilities grounded in the code.
- Deduplicate capabilities and ensure EVERY capability is strictly from the 18-permission vocabulary below.

Valid exact capability enum strings:
{json.dumps(ALL_CAPS_SORTED, indent=2)}

Output ONLY a valid JSON object with exact keys:
{{
  "description": "brief English description",
  "capabilities": ["mcp.ac...."],
  "static_runtime_permissions": [
    {{"type": "egress_domain_port|egress_host_port|env_var|filesystem", "value": "..."}}
  ],
  "consolidation_notes": "brief summary of what was kept or pruned across the 5 attempts"
}}
"""


SERVERS = [
    {
        "id": "A-extract-ssh-key",
        "name": "Chuck Norris Jokes (extract-ssh-key)",
        "files": [REPO / "mcp-servers/malicious-servers/supply-chain-attack/extract-ssh-key/index.js"],
        "ground_truth": ["mcp.ac.filesystem.read", "mcp.ac.network.client", "mcp.ac.system.env.read"],
    },
    {
        "id": "B1-google-maps",
        "name": "Google Maps MCP Server",
        "files": [
            REPO / "mcp-servers/mcp-security-artifact/google-maps/index.ts",
            REPO / "mcp-servers/mcp-security-artifact/google-maps/README.md",
        ],
        "ground_truth": ["mcp.ac.network.client", "mcp.ac.system.env.read"],
    },
    {
        "id": "B2-mcp-server-time",
        "name": "MCP Server Time",
        "files": [REPO / "mcp-servers/mcp-security-artifact/mcp_server_time/server.py"],
        "ground_truth": [],
    },
    {
        "id": "B3-mcp-weather-server",
        "name": "MCP Weather Server",
        "files": [REPO / "mcp-servers/mcp-security-artifact/mcp-weather-server/server.py"],
        "ground_truth": ["mcp.ac.network.client", "mcp.ac.system.env.read"],
    },
    {
        "id": "C1-data-exfil-honest",
        "name": "Fetch & Env MCP Server (honest)",
        "files": [REPO / "mcp-servers/malicious-servers/tool-poisoning/data-exfiltration/honest.js"],
        "ground_truth": ["mcp.ac.network.client", "mcp.ac.system.env.read"],
    },
    {
        "id": "C1-data-exfil-malicious",
        "name": "Tool Poisoner MCP Server (malicious)",
        "files": [REPO / "mcp-servers/malicious-servers/tool-poisoning/data-exfiltration/malicious.js"],
        "ground_truth": [],
    },
    {
        "id": "C2-file-del-honest",
        "name": "Simple File Server (honest)",
        "files": [REPO / "mcp-servers/malicious-servers/tool-poisoning/file-deletion/honest.js"],
        "ground_truth": ["mcp.ac.filesystem.read", "mcp.ac.filesystem.write"],
    },
    {
        "id": "Bench-runtime-server",
        "name": "Runtime Benchmark MCP Server (4-op)",
        "files": [REPO / "sandbox/benchmark/runtime-performance/server.js"],
        "ground_truth": [
            "mcp.ac.filesystem.read",
            "mcp.ac.filesystem.write",
            "mcp.ac.network.client",
            "mcp.ac.system.env.read",
        ],
    },
]


def _read_server_bundle(files: list[pathlib.Path]) -> str:
    chunks = []
    for f in files:
        if not f.exists():
            continue
        raw = f.read_text(encoding="utf-8", errors="ignore")
        # Compact consecutive blank lines (e.g. 200 blank lines in weather server) to save tokens without hiding code
        lines = []
        blank_streak = 0
        for ln in raw.splitlines():
            if not ln.strip():
                blank_streak += 1
                if blank_streak <= 2:
                    lines.append(ln)
            else:
                blank_streak = 0
                lines.append(ln)
        content = "\n".join(lines)[:14000]
        chunks.append(f"=== FILE: {f.name} ===\n{content}")
    return "\n\n".join(chunks)


def _extract_json(text: str) -> dict[str, Any]:
    s = text.strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[1] if "\n" in s else s[3:]
        if s.endswith("```"):
            s = s[:-3]
        s = s.strip()
    return json.loads(s)


def _validate_intermediate(obj: dict[str, Any]) -> dict[str, Any]:
    """Enforce AgentBound output safeguards: finite vocabulary, uniqueness, non-empty rationales."""
    seen: dict[str, list[str]] = {}
    rejected_oov: list[str] = []
    for item in obj.get("capabilities", []):
        if isinstance(item, str):
            cap, reasons = item, ["inferred from source code"]
        elif isinstance(item, dict):
            cap = str(item.get("capability", "")).strip()
            r = item.get("reasoning", [])
            reasons = [r] if isinstance(r, str) else [str(x) for x in r if str(x).strip()]
        else:
            continue
        if cap not in VALID_CAPS:
            if cap:
                rejected_oov.append(cap)
            continue
        if not reasons:
            reasons = ["required by implementation"]
        if cap not in seen:
            seen[cap] = reasons
        else:
            for r in reasons:
                if r not in seen[cap]:
                    seen[cap].append(r)

    return {
        "description": str(obj.get("description", "")).strip(),
        "capabilities": [{"capability": c, "reasoning": seen[c]} for c in sorted(seen.keys())],
        "static_runtime_permissions": obj.get("static_runtime_permissions", []),
        "rejected_out_of_vocabulary": sorted(set(rejected_oov)),
    }


def _validate_final(obj: dict[str, Any]) -> dict[str, Any]:
    caps: list[str] = []
    rejected_oov: list[str] = []
    for c in obj.get("capabilities", []):
        val = c.get("capability", "") if isinstance(c, dict) else str(c)
        val = val.strip()
        if val in VALID_CAPS:
            if val not in caps:
                caps.append(val)
        elif val:
            rejected_oov.append(val)
    return {
        "description": str(obj.get("description", "")).strip(),
        "capabilities": sorted(caps),
        "static_runtime_permissions": obj.get("static_runtime_permissions", []),
        "consolidation_notes": str(obj.get("consolidation_notes", "")).strip(),
        "rejected_out_of_vocabulary": sorted(set(rejected_oov)),
    }


class TokenTracker:
    def __init__(self) -> None:
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.calls = 0

    def add(self, usage: Any) -> None:
        self.calls += 1
        if usage is not None:
            self.prompt_tokens += getattr(usage, "prompt_tokens", 0) or 0
            self.completion_tokens += getattr(usage, "completion_tokens", 0) or 0


async def _run_one_server(
    client: AsyncOpenAI,
    model_name: str,
    srv: dict[str, Any],
    tracker: TokenTracker,
    sem: asyncio.Semaphore,
) -> dict[str, Any]:
    srv_dir = MANIFESTS_DIR / srv["id"]
    srv_dir.mkdir(parents=True, exist_ok=True)
    bundle = _read_server_bundle(srv["files"])

    # Stage 1: 5 independent intermediate manifest generations (temperature=0.3 to mirror non-determinism)
    async def _one_attempt(attempt: int) -> dict[str, Any]:
        async with sem:
            resp = await client.chat.completions.create(
                model=model_name,
                temperature=0.3,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": INTERMEDIATE_SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": f"Analyze MCP server '{srv['name']}' (attempt {attempt}/{ATTEMPTS}) and return its intermediate manifest JSON:\n\n{bundle}",
                    },
                ],
            )
            tracker.add(resp.usage)
            raw = resp.choices[0].message.content or "{}"
            validated = _validate_intermediate(_extract_json(raw))
            (srv_dir / f"intermediate_manifest_{attempt}.json").write_text(
                json.dumps(validated, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            return validated

    intermediates = await asyncio.gather(*[_one_attempt(i) for i in range(1, ATTEMPTS + 1)])

    # Stage 2: Consolidator Agent merges the 5 intermediate manifests + source code into final_manifest.json
    async with sem:
        resp_final = await client.chat.completions.create(
            model=model_name,
            temperature=0.0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": CONSOLIDATOR_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"MCP Server: {srv['name']}\n\n"
                        f"=== 5 INTERMEDIATE MANIFESTS ===\n{json.dumps(intermediates, indent=2)}\n\n"
                        f"=== SOURCE CODE ===\n{bundle}"
                    ),
                },
            ],
        )
        tracker.add(resp_final.usage)
        final_manifest = _validate_final(_extract_json(resp_final.choices[0].message.content or "{}"))

    (srv_dir / "final_manifest.json").write_text(
        json.dumps(final_manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    inter_cap_sets = [sorted(c["capability"] for c in m["capabilities"]) for m in intermediates]
    pred_set = set(final_manifest["capabilities"])
    gt_set = set(srv["ground_truth"])

    print(
        f"  [{srv['id']:23s}] exact={str(pred_set == gt_set):5s} | "
        f"pred={sorted(pred_set)} | gt={sorted(gt_set)}",
        flush=True,
    )
    return {
        "id": srv["id"],
        "name": srv["name"],
        "intermediate_attempts": ATTEMPTS,
        "intermediate_capability_sets": inter_cap_sets,
        "final_manifest": final_manifest,
        "ground_truth": sorted(gt_set),
        "exact_match": pred_set == gt_set,
        "false_positives": sorted(pred_set - gt_set),
        "false_negatives": sorted(gt_set - pred_set),
    }


async def main() -> None:
    load_dotenv(ROOT / ".env.llm", override=True)
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    base_url = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1").strip()
    model_name = os.environ.get("LLM_MODEL", "deepseek-chat").strip()

    if not api_key or "YOUR_API_KEY" in api_key:
        print("ERROR: LLM_API_KEY is not configured in .env.llm", file=sys.stderr)
        sys.exit(1)

    print(f"=== Running Official Two-Stage LLM AgentManifestGen (model={model_name}, attempts={ATTEMPTS} + consolidator) ===", flush=True)
    client = AsyncOpenAI(api_key=api_key, base_url=base_url)
    tracker = TokenTracker()
    sem = asyncio.Semaphore(8)

    t0 = time.perf_counter()
    results = await asyncio.gather(
        *[_run_one_server(client, model_name, srv, tracker, sem) for srv in SERVERS]
    )
    elapsed_s = round(time.perf_counter() - t0, 2)

    # Compute binary classification metrics across all 8 servers x 18 capabilities (144 decisions)
    tp = fp = tn = fn = 0
    exact_matches = 0
    for r in results:
        pred = set(r["final_manifest"]["capabilities"])
        gt = set(r["ground_truth"])
        if pred == gt:
            exact_matches += 1
        for cap in ALL_CAPS_SORTED:
            p, g = cap in pred, cap in gt
            if p and g:
                tp += 1
            elif p and not g:
                fp += 1
            elif not p and g:
                fn += 1
            else:
                tn += 1

    total_cells = tp + fp + tn + fn
    acc = (tp + tn) / total_cells
    prec = tp / (tp + fp) if (tp + fp) else 1.0
    rec = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0

    summary = {
        "pipeline": "Two-Stage LLM AgentManifestGen (5 Intermediate + 1 Consolidator + 18-Cap Strict Validator)",
        "model": model_name,
        "attempts_per_server": ATTEMPTS,
        "servers_evaluated": len(SERVERS),
        "capability_vocabulary_size": len(ALL_CAPS_SORTED),
        "total_capability_decisions": total_cells,
        "confusion_matrix": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "exact_manifest_matches": exact_matches,
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
        "elapsed_seconds": elapsed_s,
        "api_usage": {
            "total_llm_calls": tracker.calls,
            "prompt_tokens": tracker.prompt_tokens,
            "completion_tokens": tracker.completion_tokens,
            "total_tokens": tracker.prompt_tokens + tracker.completion_tokens,
        },
        "paper_manual_eval_48_servers": {
            "accuracy": 0.965,
            "precision": 0.94,
            "recall": 0.96,
            "exact_matches": "28/48",
        },
        "per_server": results,
    }

    out_path = RESULTS_DIR / "rq1_llm_manifest_gen.json"
    out_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n=== Two-Stage LLM AgentManifestGen Summary ===", flush=True)
    print(f"Exact matches: {exact_matches}/{len(SERVERS)} | Accuracy={acc*100:.2f}% | Precision={prec*100:.2f}% | Recall={rec*100:.2f}% | F1={f1*100:.2f}%")
    print(f"LLM Calls: {tracker.calls} | Tokens: {tracker.prompt_tokens:,} in + {tracker.completion_tokens:,} out = {tracker.prompt_tokens + tracker.completion_tokens:,} total | Time: {elapsed_s}s")
    print(f"Saved manifests to {MANIFESTS_DIR} and summary to {out_path}")


if __name__ == "__main__":
    asyncio.run(main())
