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
  <span class="go">Open</span>
</a>''')

empty = '<p class="empty">Nothing is listed here right now.</p>'
page = f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(cfg['title'])}</title>
<meta name="robots" content="noindex">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap">
<style>
body{{margin:0;background:#F6F7F9;color:#0F1115;font:400 17px/1.6 Manrope,system-ui,Arial,sans-serif}}
.wrap{{max-width:960px;margin:0 auto;padding:0 24px}}
header{{background:#fff;color:#0F1115;padding:72px 0 56px;border-bottom:1px solid #E7E8EC}}
h1,h2{{font-family:Manrope,Arial,sans-serif;font-weight:800;letter-spacing:-.02em;line-height:1.1;margin:0}}
h1{{font-size:clamp(32px,5vw,48px)}}
header p{{color:#5D6472;max-width:720px;margin:16px 0 0;font-size:18px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:18px;margin:40px 0}}
a.card{{display:flex;flex-direction:column;gap:8px;background:#fff;border:1px solid #E7E8EC;border-radius:16px;box-shadow:0 1px 2px rgba(16,24,40,.05);padding:24px;text-decoration:none;color:inherit;transition:border-color .15s,transform .15s}}
a.card:hover{{border-color:#5B2A86;transform:translateY(-2px)}}
.kind{{font-size:13px;font-weight:700;color:#0E7C66}}
.card h2{{font-size:24px}} .card p{{margin:0;color:#4A5568;font-size:15.5px}}
.go{{margin-top:auto;align-self:flex-start;background:#5B2A86;color:#fff;border-radius:999px;padding:6px 16px;font-weight:700;font-size:14px}}
.empty{{color:#4A5568;margin:40px 0}}
footer{{border-top:1px solid #E7E8EC;padding:24px 0 48px;color:#4A5568;font-size:14px}}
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
