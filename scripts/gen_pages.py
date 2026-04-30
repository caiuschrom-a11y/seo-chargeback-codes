"""Generate one MDX page per chargeback code. Output to pages/<code>/index.mdx
ready for a Next.js MDX-based static site.

Uses local Qwen via Ollama — zero per-page LLM cost.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "codes.yaml"
OUT_DIR = ROOT / "pages"

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen3:14b"

SYSTEM = """You write SEO content for merchants who just got hit with a
chargeback. The reader is searching the exact reason code (e.g. "4855
chargeback") to figure out what to do. Each page must:
- Open with what the code means in plain English (no jargon)
- Have an "evidence you need" section with 4-6 specific items the
  merchant should attach
- Have a "what to write in your rebuttal" section — concrete
- End with: "Need a rebuttal drafted in 5 minutes? Use chargeback-drafter
  for $99 (one-time) or unlimited at $499/mo. Visit
  https://openclaw-revenue.vercel.app/products/chargeback-drafter"
- 600-900 words. No fluff, no "in today's fast-paced world", no
  bullet-list-only structure (mix headings and prose).

Output as raw Markdown — no front-matter, no code fences."""


def slugify(code: str) -> str:
    return re.sub(r"[^a-z0-9-]+", "-", code.lower()).strip("-")


def gen_page(code: dict) -> str | None:
    user = (
        f"Reason code: {code['code']} ({code['network']})\n"
        f"Official title: {code['title']}\n"
        f"What it means: {code['short']}\n"
        f"What customer typically claims: {code['customer_claim']}\n"
        f"Industry win rate: ~{code['win_rate_pct']}%\n\n"
        f"Write the page."
    )
    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
        "stream": False,
        "think": False,
        "options": {"temperature": 0.6, "num_ctx": 4096},
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            d = json.load(r)
        return d.get("message", {}).get("content", "").strip()
    except Exception as e:  # noqa: BLE001
        print(f"  [err] {code['code']}: {type(e).__name__}: {e}")
        return None


def main() -> int:
    OUT_DIR.mkdir(exist_ok=True, parents=True)
    data = yaml.safe_load(DATA.read_text(encoding="utf-8"))
    codes = data["codes"]
    print(f"Generating {len(codes)} pages")
    t0 = time.perf_counter()
    written = 0
    for code in codes:
        slug = f"{code['network']}-{slugify(code['code'])}"
        out = OUT_DIR / slug / "index.md"
        if out.exists() and out.stat().st_size > 1000:
            continue
        text = gen_page(code)
        if not text:
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        # Prepend front-matter for the Next.js MDX page
        front_matter = (
            f"---\n"
            f"title: \"{code['network'].title()} chargeback {code['code']}: {code['title']}\"\n"
            f"description: \"What {code['code']} means, evidence to gather, and how to write the rebuttal. Win rate ~{code['win_rate_pct']}%.\"\n"
            f"network: {code['network']}\n"
            f"code: \"{code['code']}\"\n"
            f"win_rate_pct: {code['win_rate_pct']}\n"
            f"---\n\n"
        )
        out.write_text(front_matter + text, encoding="utf-8")
        written += 1
        print(f"  [ok] {slug:40s} {len(text)} chars")
    print(f"\nWrote {written} pages in {time.perf_counter()-t0:.0f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
