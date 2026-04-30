"""Convert each pages/<slug>/index.md → static HTML in dist/<slug>/index.html.
Generates an index page listing all codes by network.
Standalone-deployable to Vercel."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / "pages"
DIST = ROOT / "dist"


CSS = """
<style>
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; max-width: 760px; margin: 0 auto; padding: 32px 24px; color: #1a1a1a; line-height: 1.65; }
  h1 { font-size: 32px; font-weight: 800; margin-top: 0; }
  h2 { font-size: 22px; margin-top: 36px; border-bottom: 1px solid #e5e7eb; padding-bottom: 8px; }
  h3 { font-size: 18px; margin-top: 24px; }
  a { color: #1d4ed8; }
  code { background: #f3f4f6; padding: 1px 6px; border-radius: 3px; font-size: 90%; }
  .badge { display: inline-block; padding: 4px 10px; background: #f3f4f6; border-radius: 4px; font-size: 12px; color: #4b5563; margin-bottom: 16px; }
  .cta { margin-top: 32px; padding: 20px; background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; }
  .cta a { font-weight: 700; }
  .meta { color: #6b7280; font-size: 14px; }
  .net { font-size: 13px; color: #4b5563; text-transform: uppercase; letter-spacing: 0.05em; }
  ul.codelist { list-style: none; padding: 0; columns: 2; column-gap: 24px; }
  ul.codelist li { padding: 4px 0; break-inside: avoid; }
  ul.codelist a { display: block; }
  .sub { color: #6b7280; font-size: 13px; }
  .footer { margin-top: 48px; padding-top: 24px; border-top: 1px solid #e5e7eb; color: #6b7280; font-size: 13px; }
</style>
"""


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Parse simple YAML-ish front-matter. Returns ({key:val}, body)."""
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    fm_text, body = parts[1], parts[2]
    fm: dict[str, str] = {}
    for line in fm_text.strip().splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip().strip('"')
    return fm, body.strip()


def render_md(md: str) -> str:
    """Tiny markdown → HTML renderer. Just enough for our pages."""
    html: list[str] = []
    in_code = False
    for raw in md.splitlines():
        line = raw.rstrip()
        if line.startswith("```"):
            in_code = not in_code
            html.append("<pre>" if in_code else "</pre>")
            continue
        if in_code:
            html.append(line)
            continue
        if line.startswith("### "):
            html.append(f"<h3>{line[4:]}</h3>")
        elif line.startswith("## "):
            html.append(f"<h2>{line[3:]}</h2>")
        elif line.startswith("# "):
            html.append(f"<h1>{line[2:]}</h1>")
        elif line.startswith("- "):
            html.append(f"<li>{inline(line[2:])}</li>")
        elif not line.strip():
            html.append("")
        else:
            html.append(f"<p>{inline(line)}</p>")
    # Wrap consecutive <li>s in <ul>
    out = "\n".join(html)
    out = re.sub(r"((?:<li>.*?</li>\s*)+)", r"<ul>\1</ul>", out, flags=re.DOTALL)
    return out


def inline(text: str) -> str:
    text = re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"`(.+?)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    return text


def page_html(title: str, description: str, body_html: str, network: str, code: str, win_rate: str) -> str:
    return f"""<!DOCTYPE html>
<html lang=en>
<head>
  <meta charset=utf-8>
  <meta name=viewport content="width=device-width,initial-scale=1">
  <title>{title}</title>
  <meta name=description content="{description}">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{description}">
  {CSS}
</head>
<body>
  <a href="/" style="text-decoration:none;color:#6b7280;font-size:13px">← All chargeback codes</a>
  <span class=badge>{network.upper()} · {code} · ~{win_rate}% win rate</span>
  {body_html}
  <div class=cta>
    <strong>Need this drafted in 5 minutes?</strong>
    <p>Paste your dispute info into <a href="https://openclaw-revenue.vercel.app/products/chargeback-drafter">chargeback-drafter</a> and get an attorney-reviewable rebuttal. $99 one-time per dispute, $499/mo unlimited.</p>
  </div>
  <div class=footer>
    Reference: <a href="https://www.visa.com/dispute-management">Visa</a> · <a href="https://www.mastercard.us/en-us/business/overview.html">Mastercard</a> · <a href="https://www.americanexpress.com/us/merchant/">Amex</a> · <a href="https://www.discoverglobalnetwork.com">Discover</a>
  </div>
</body>
</html>"""


def index_html(rows: list[dict]) -> str:
    by_net: dict[str, list[dict]] = {}
    for r in rows:
        by_net.setdefault(r["network"], []).append(r)
    sections = []
    for net in sorted(by_net):
        items = sorted(by_net[net], key=lambda r: r["code"])
        lis = "\n".join(
            f'<li><a href="/{r["slug"]}/"><code>{r["code"]}</code> {r["title"]}</a><div class=sub>~{r["win_rate"]}% win rate</div></li>'
            for r in items
        )
        sections.append(f'<h2 class=net>{net}</h2><ul class=codelist>{lis}</ul>')
    return f"""<!DOCTYPE html>
<html lang=en>
<head>
  <meta charset=utf-8>
  <meta name=viewport content="width=device-width,initial-scale=1">
  <title>Chargeback reason codes — winrate guide for merchants | openclaw</title>
  <meta name=description content="One page per chargeback reason code (Visa, Mastercard, Amex, Discover). What it means, how to win, evidence to gather. Plus a 5-minute rebuttal-letter tool.">
  {CSS}
</head>
<body>
  <h1>Chargeback reason codes — the merchant's field guide</h1>
  <p class=meta>Got a chargeback? Find your reason code below. Each page explains what it means, the customer's claim, and the specific evidence to fight back. {len(rows)} codes covered.</p>
  <div class=cta>
    <strong>Don't have time to draft a rebuttal yourself?</strong>
    <p>Use <a href="https://openclaw-revenue.vercel.app/products/chargeback-drafter">chargeback-drafter</a> — paste the dispute reason + your evidence, get a rebuttal letter back in 5 min. $99 one-time, $499/mo unlimited.</p>
  </div>
  {''.join(sections)}
  <div class=footer>Sources: official Visa, Mastercard, Amex, Discover dispute reason guides. Win rates are illustrative defaults — actual rates depend on your evidence and history.</div>
</body>
</html>"""


def main() -> int:
    DIST.mkdir(exist_ok=True)
    rows: list[dict] = []
    for p in sorted(PAGES.iterdir()):
        if not p.is_dir():
            continue
        md_file = p / "index.md"
        if not md_file.exists():
            continue
        text = md_file.read_text(encoding="utf-8", errors="replace")
        fm, body = parse_frontmatter(text)
        title = fm.get("title", p.name)
        description = fm.get("description", "")
        network = fm.get("network", "")
        code = fm.get("code", "")
        win_rate = fm.get("win_rate_pct", "?")
        body_html = render_md(body)
        out_dir = DIST / p.name
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / "index.html"
        out_file.write_text(page_html(title, description, body_html, network, code, win_rate), encoding="utf-8")
        rows.append({"slug": p.name, "title": title.split(":")[1].strip() if ":" in title else title,
                     "network": network, "code": code, "win_rate": win_rate})
    # Index page
    (DIST / "index.html").write_text(index_html(rows), encoding="utf-8")
    print(f"Wrote {len(rows)} pages + index to {DIST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
