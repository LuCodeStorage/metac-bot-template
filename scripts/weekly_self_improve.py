import ast
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import litellm

MAIN_PATH = Path("main.py")
LOG_PATH = Path("improvement_log.md")
MODEL = "gemini/gemini-3.5-flash-lite"
FENCE = "`" * 3

REQUIRED_MARKERS = [
    "_rate_limited_acompletion",
    "check_environment(strict=False)",
    "class FallTemplateBot2026",
    'if __name__ == "__main__":',
]


def fetch_resolved_summary(token: str) -> str:
    """解決済み問題のみを取得（オープン中・予定の問題は一切取得しない）"""
    try:
        res = subprocess.run(
            ["uv", "run", "--group", "integrations", "bot-review", "review", "--resolved-since", "14"],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if res.returncode == 0 and len(res.stdout.strip()) > 100:
            return res.stdout.strip()[:12000]
    except Exception:
        pass

    url = "https://www.metaculus.com/api/posts/?statuses=resolved&limit=30&order_by=-actual_resolve_time"
    req = urllib.request.Request(url, headers={"Authorization": f"Token {token}"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    items = []
    for post in data.get("results", []):
        q = post.get("question") or {}
        my_f = q.get("my_forecasts") or {}
        if not my_f.get("latest") and not my_f.get("history"):
            continue
        if q.get("resolution") is None:
            continue
        items.append(
            {
                "id": post.get("id"),
                "title": post.get("title"),
                "type": q.get("type"),
                "resolution": q.get("resolution"),
                "my_latest": my_f.get("latest"),
            }
        )
    return json.dumps(items, ensure_ascii=False, indent=2)[:12000] if items else ""


def extract_summary_and_patches(text: str) -> tuple[str, list[tuple[str, str]]]:
    summary_match = re.search(r"<SUMMARY>(.*?)</SUMMARY>", text, re.DOTALL)
    summary = summary_match.group(1).strip() if summary_match else "Weekly prompt calibration update"
    patches = re.findall(
        r"<PATCH>\s*<OLD>\n?(.*?)\n?</OLD>\s*<NEW>\n?(.*?)\n?</NEW>\s*</PATCH>",
        text,
        re.DOTALL,
    )
    return summary, patches


def main() -> None:
    token = os.environ.get("METACULUS_TOKEN", "").strip()
    if not token or not os.environ.get("GEMINI_API_KEY", "").strip():
        print("METACULUS_TOKEN or GEMINI_API_KEY is missing. Skipping.")
        sys.exit(0)

    resolved_data = fetch_resolved_summary(token)
    if not resolved_data:
        print("No newly resolved predictions found. Skipping update.")
        sys.exit(0)

    current_code = MAIN_PATH.read_text(encoding="utf-8")

    prompt = f"""You are optimizing a Metaculus FutureEval forecasting bot (main.py) based ONLY on already-resolved questions below.

## Resolved Questions & Bot Performance (Past 14 Days)
{resolved_data}

## Current main.py
{FENCE}python
{current_code}
{FENCE}

## Strict Rules
1. Improve ONLY the prompt strings or parsing instructions inside FallTemplateBot2026 (e.g., calibration, base-rate anchoring, reducing overconfidence, ensuring Date/Numeric percentile formatting).
2. DO NOT modify _rate_limited_acompletion, check_environment(strict=False), predictions_per_research_report=1, _structure_output_validation_samples = 1, or the __main__ block.
3. Return ONLY 1 to 2 small, targeted search-and-replace patches. Do NOT output the whole file.
4. Each <OLD> block must match the exact verbatim text (including indentation) from Current main.py and appear only once in the file.
5. Output format:
<SUMMARY>
- 変更点の簡潔な日本語要約（最大3点）
</SUMMARY>
<PATCH>
<OLD>
exact original lines from main.py
</OLD>
<NEW>
exact replacement lines
</NEW>
</PATCH>
"""

    response = litellm.completion(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    content = response.choices[0].message.content or ""
    summary, patches = extract_summary_and_patches(content)

    if not patches:
        print("No patches proposed. Skipping.")
        sys.exit(0)

    new_code = current_code
    applied = 0
    for old, new in patches:
        if old and new and old != new and new_code.count(old) == 1:
            new_code = new_code.replace(old, new, 1)
            applied += 1

    if applied == 0 or new_code == current_code:
        print("No matching unique patches could be applied. Skipping.")
        sys.exit(0)

    missing = [m for m in REQUIRED_MARKERS if m not in new_code]
    if missing:
        print(f"Safety check failed (missing markers: {missing}). Aborting.")
        sys.exit(1)

    try:
        ast.parse(new_code)
    except SyntaxError as e:
        print(f"Syntax check failed: {e}. Aborting.")
        sys.exit(1)

    MAIN_PATH.write_text(new_code, encoding="utf-8")

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    log_entry = f"\n## {now} ({applied} patch(es))\n{summary}\n"
    if LOG_PATH.exists():
        LOG_PATH.write_text(LOG_PATH.read_text(encoding="utf-8") + log_entry, encoding="utf-8")
    else:
        LOG_PATH.write_text("# Weekly Self-Improvement Log\n" + log_entry, encoding="utf-8")

    print(f"Successfully applied {applied} patch(es) to main.py and updated improvement_log.md.")


if __name__ == "__main__":
    main()
