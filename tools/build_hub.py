#!/usr/bin/env python3
"""Build the companies hub page (docs/index.html) from companies.json.

visibility per company:
  listed    - folder is published and shown on the hub page
  unlisted  - folder is published but not shown on the hub (anyone with the link can still open it)
  hidden    - folder is not published: it is moved out of docs/ into hidden/ (gitignored), so it
              disappears from the site and from new commits. Set it back to listed or unlisted
              and rerun to restore it.

Usage: python3 tools/build_hub.py
"""
import html
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS, HIDDEN = ROOT / "docs", ROOT / "hidden"
cfg = json.loads((ROOT / "companies.json").read_text())
e = html.escape

cards = []
for c in cfg["companies"]:
    live, parked = DOCS / c["slug"], HIDDEN / c["slug"]
    vis = c.get("visibility", "listed")
    if vis == "hidden":
        if live.exists():
            HIDDEN.mkdir(exist_ok=True)
            if parked.exists():
                shutil.rmtree(parked)
            shutil.move(str(live), str(parked))
        print(f"{c['slug']}: hidden")
        continue
    if not live.exists() and parked.exists():
        shutil.move(str(parked), str(live))
    if not live.exists():
        print(f"{c['slug']}: WARNING no docs/{c['slug']}/ folder; build it first")
        continue
    print(f"{c['slug']}: {vis}")
    if vis == "listed":
        cards.append(f'''<a class="card" href="{e(c['slug'])}/">
  <span class="kind">{e(c.get('role', ''))} · {e(c.get('date', ''))}</span>
  <h2>{e(c['name'])}</h2>
  <p>{e(c.get('summary', ''))}</p>
  <span class="go">Open &rarr;</span>
</a>''')

empty = '<p class="empty">Nothing is listed here right now.</p>'
page = f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(cfg['title'])}</title>
<meta name="robots" content="noindex">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;600;700&display=swap">
<style>
body{{margin:0;background:#F7F6F2;color:#14213D;font:400 17px/1.6 Inter,system-ui,Arial,sans-serif}}
.wrap{{max-width:960px;margin:0 auto;padding:0 24px}}
header{{background:#14213D;color:#F7F6F2;padding:64px 0 48px}}
h1,h2{{font-family:'Space Grotesk',Inter,Arial,sans-serif;line-height:1.15;margin:0}}
h1{{font-size:clamp(32px,5vw,48px)}}
header p{{color:#C9D3E2;max-width:720px;margin:16px 0 0;font-size:18px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:18px;margin:40px 0}}
a.card{{display:flex;flex-direction:column;gap:8px;background:#fff;border:1px solid #E1DED5;border-radius:14px;padding:24px;text-decoration:none;color:inherit;transition:border-color .15s,transform .15s}}
a.card:hover{{border-color:#1D5FA0;transform:translateY(-2px)}}
.kind{{font-size:12px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:#1D5FA0}}
.card h2{{font-size:24px}} .card p{{margin:0;color:#4A5568;font-size:15.5px}}
.go{{margin-top:auto;padding-top:8px;font-weight:600;color:#1D5FA0}}
.empty{{color:#4A5568;margin:40px 0}}
footer{{border-top:1px solid #E1DED5;padding:24px 0 48px;color:#4A5568;font-size:14px}}
</style></head><body>
<header><div class="wrap"><h1>{e(cfg['title'])}</h1><p>{e(cfg['intro'])}</p></div></header>
<main class="wrap"><div class="cards">
{chr(10).join(cards) or empty}
</div></main>
<footer><div class="wrap">Prepared by {e(cfg['owner'])}. Independent work: not affiliated with or endorsed by the companies shown.</div></footer>
</body></html>
'''
(DOCS / "index.html").write_text(page, encoding="utf-8")
print("wrote docs/index.html")
