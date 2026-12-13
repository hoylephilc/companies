#!/usr/bin/env python3
"""Build the Nava portfolio (docs/nava/) from the FinOps project folder.

Usage: python3 tools/build_nava.py /path/to/finops  [site_dir, default docs/nava]

Copies the dashboard, forecasting and governance pages, turns the three
slide decks into self-contained HTML viewers (speaker notes removed),
rewrites links between pages so they stay inside the site, and adds a
small site bar with the synthetic-data and independence notice.
"""
import json
import re
import shutil
import sys
from pathlib import Path

SRC = Path(sys.argv[1] if len(sys.argv) > 1 else "/mnt/project-files/finops")
SITE = Path(sys.argv[2] if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent / "docs" / "nava")

# claude.ai artifact links used inside the pages -> paths within the site (relative to site root)
ARTIFACT_MAP = {
    "https://claude.ai/artifact/XtgpKMPpyQ5typTzFEE5dZ": "dashboard/",
    "https://claude.ai/artifact/1AKrqJ6iCg7r9CCZQA4FE9": "decks/monthly-spend-review/",
    "https://claude.ai/artifact/5Z9F3EHBYGRfEdEdYP4MRj": "forecast/",
    "https://claude.ai/artifact/QGvCbCz6V2UNs5MVgdFFrM": "governance/",
    "https://claude.ai/artifact/3f9a7cPaxcpKLj5VJAXjbQ": "decks/nava-financial-state/",
    "https://claude.ai/artifact/Hx6ho9sxSjrM58nGsnt1XH": "decks/nava-technology-spend/",
    "https://claude.ai/artifact/Q96HV1eNhHMUzJJmRuyXM5": "data-map/",
}

THEME_FONT = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap">'


def theme_links(root: str) -> str:
    return THEME_FONT + f'\n<link rel="stylesheet" href="{root}../assets/theme.css">\n'


BAR_CSS = """
<style id="site-bar-css">
.pf-bar{font:500 13px/1.4 Inter,system-ui,-apple-system,Segoe UI,Arial,sans-serif;background:#14213D;color:#E8ECF3;
  display:flex;flex-wrap:wrap;gap:6px 18px;align-items:center;padding:8px 18px;position:relative;z-index:9999}
.pf-bar a{color:#fff;text-decoration:none;font-weight:600}
.pf-bar a:hover{text-decoration:underline}
.pf-bar .pf-tag{background:#F0A95B;color:#14213D;border-radius:4px;padding:1px 8px;font-weight:700;font-size:12px;letter-spacing:.03em}
.pf-bar .pf-note{opacity:.85}
@media print{.pf-bar{display:none}}
</style>
"""


def bar(root: str) -> str:
    return (
        f'<div class="pf-bar"><a href="{root}">&larr; Nava portfolio</a>'
        '<span class="pf-tag">SYNTHETIC SPEND DATA</span>'
        '<span class="pf-note">Real public contract data (USAspending) with synthetic cloud, tool and AI spend. '
        'Independent work, not affiliated with or endorsed by Nava PBC.</span></div>'
    )


def rewrite_links(html: str, root: str) -> str:
    for url, path in ARTIFACT_MAP.items():
        html = html.replace(url, root + path)
    # open-in-new-tab is wrong for same-site links
    html = re.sub(r'(href="' + re.escape(root) + r'[^"]*")\s+target="_blank"(\s+rel="[^"]*")?', r"\1", html)
    return html


def strip_claude_meta(html: str) -> str:
    return re.sub(r'<meta name="claude:[^"]*"[^>]*>\s*', "", html)


def page(src: Path, dest_dir: str, depth: int):
    root = "../" * depth
    html = src.read_text(encoding="utf-8")
    html = strip_claude_meta(rewrite_links(html, root))
    html = html.replace("</head>", BAR_CSS + theme_links(root) + "</head>", 1)
    html = re.sub(r"<body([^>]*)>", lambda m: f"<body{m.group(1)}>\n" + bar(root), html, count=1)
    out = SITE / dest_dir / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")


VIEWER = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
{fonts}
<style>
{css}
</style>
<style>
html,body{{margin:0;height:100%;background:#1b1d22}}
body{{display:flex;flex-direction:column}}
#stage{{flex:1;position:relative;overflow:hidden}}
#deck{{position:absolute;left:50%;top:50%;width:1920px;height:1080px;transform-origin:center center}}
#deck>section{{position:absolute;inset:0;width:1920px;height:1080px;box-sizing:border-box;overflow:hidden;margin:0;display:none}}
#deck>section.on{{display:flex}}
#deck aside{{display:none}}
.pf-ctl{{display:flex;gap:10px;align-items:center;justify-content:center;padding:8px;font:500 13px Inter,system-ui,Arial,sans-serif;color:#cfd5df;background:#111317}}
.pf-ctl button,.pf-ctl a.btn{{background:#2a2e36;color:#fff;border:0;border-radius:6px;padding:6px 14px;font:inherit;cursor:pointer;text-decoration:none}}
.pf-ctl button:hover,.pf-ctl a.btn:hover{{background:#3a404b}}
@media print{{
  @page{{size:1920px 1080px;margin:0}}
  html,body{{height:auto;background:none;display:block}}
  .pf-ctl,.pf-bar{{display:none}}
  #stage{{overflow:visible}}
  #deck{{position:static;transform:none!important;height:auto}}
  #deck>section{{position:relative;display:flex!important;page-break-after:always;break-after:page}}
}}
</style>
{bar_css}
{theme}
</head><body>
{bar}
<div id="stage"><div id="deck">
{slides}
</div></div>
<div class="pf-ctl"><button id="prev" aria-label="Previous slide">&larr; Prev</button><span id="count"></span>
<button id="next" aria-label="Next slide">Next &rarr;</button>
<a class="btn" href="{pdf}" download>Download PDF</a></div>
<script>
(function(){{
  var s=[].slice.call(document.querySelectorAll('#deck>section')),i=0,deck=document.getElementById('deck'),stage=document.getElementById('stage');
  function fit(){{var k=Math.min(stage.clientWidth/1920,stage.clientHeight/1080);deck.style.transform='translate(-50%,-50%) scale('+k+')';}}
  function go(n){{i=Math.max(0,Math.min(s.length-1,n));s.forEach(function(e,j){{e.classList.toggle('on',j===i)}});
    document.getElementById('count').textContent=(i+1)+' / '+s.length;history.replaceState(null,'','#'+(i+1));}}
  document.getElementById('prev').onclick=function(){{go(i-1)}};
  document.getElementById('next').onclick=function(){{go(i+1)}};
  stage.addEventListener('click',function(e){{if(e.target.closest('a'))return;go(e.clientX<stage.clientWidth/3?i-1:i+1)}});
  document.addEventListener('keydown',function(e){{
    if(['ArrowRight','PageDown',' '].indexOf(e.key)>=0){{e.preventDefault();go(i+1)}}
    else if(['ArrowLeft','PageUp'].indexOf(e.key)>=0){{e.preventDefault();go(i-1)}}
    else if(e.key==='Home')go(0);else if(e.key==='End')go(s.length-1);}});
  var tx=null;stage.addEventListener('touchstart',function(e){{tx=e.touches[0].clientX}},{{passive:true}});
  stage.addEventListener('touchend',function(e){{if(tx===null)return;var d=e.changedTouches[0].clientX-tx;if(Math.abs(d)>40)go(d<0?i+1:i-1);tx=null}});
  window.addEventListener('resize',fit);fit();go((parseInt(location.hash.slice(1),10)||1)-1);
}})();
</script>
</body></html>
"""


# Public-site edits to the two research decks: drop interview-prep framing and the question slides.
DROP_SLIDES = {"nava-financial-state": {"questions"}, "nava-technology-spend": {"questions"}}
SOFTEN = [
    ("Interview prep · public sources · December 2026", "Independent research · public sources · December 2026"),
    ("Interview prep · FinOps Manager · December 2026", "Independent research · FinOps · December 2026"),
    ("Prepared for a conversation with Nava’s CFO. ", "Independent analysis from public sources. "),
    ("Why it matters to the CFO", "Why it matters for finance"),
    ("monthly cost review with the CFO", "monthly cost review with Finance leadership"),
]


def soften(slug: str, slides: str) -> str:
    drop = DROP_SLIDES.get(slug, set())
    slides = re.sub(r'<section id="([^"]*)".*?</section>\s*',
                    lambda m: "" if m.group(1) in drop else m.group(0), slides, flags=re.S)
    for a, b in SOFTEN:
        slides = slides.replace(a, b)
    return slides


def strip_notes(html: str) -> str:
    return re.sub(r"<aside\b.*?</aside>", "", html, flags=re.S)


def deck_from_slides(project_dir: Path, slug: str, root: str = "../../"):
    meta = json.loads((project_dir / "deck.json").read_text())
    css = (project_dir / "deck.css").read_text()
    fonts = "\n".join(f'<link rel="stylesheet" href="{f["href"]}">' for f in meta.get("faces", {}).values())
    slides = "\n".join(strip_notes((project_dir / "slides" / f"{sid}.html").read_text()) for sid in meta["order"])
    write_deck(slug, meta["title"], css, fonts, slides, root)


def deck_from_single(src: Path, slug: str, root: str = "../../"):
    html = src.read_text()
    title = re.search(r"<title>(.*?)</title>", html, re.S).group(1)
    fonts = "\n".join(re.findall(r'<link rel="stylesheet"[^>]*>', html))
    styles = re.findall(r"<style>(.*?)</style>", html, re.S)
    css = "\n".join(styles)
    # drop the source file's own page layout (grey body, stacked slides)
    css = re.sub(r"body\{margin:0;background:#888;\}\s*section\{[^}]*\}\s*aside\{display:none;\}", "", css)
    slides = "\n".join(strip_notes(m) for m in re.findall(r"<section\b.*?</section>", html, re.S))
    write_deck(slug, title, css, fonts, slides, root)


# The two Nava research decks are kept for private prep, not published (Phil, 2026-12-13).
# They are built into private/nava-research/, which is outside docs/ and so never deployed.
PRIVATE_DECKS = {"nava-financial-state", "nava-technology-spend"}
PRIVATE_DIR = Path(__file__).resolve().parent.parent / "private" / "nava-research"


def write_deck(slug, title, css, fonts, slides, root):
    slides = rewrite_links(soften(slug, slides), root)
    out = (PRIVATE_DIR / slug if slug in PRIVATE_DECKS else SITE / "decks" / slug) / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(VIEWER.format(title=title, fonts=fonts, css=css, slides=slides, bar_css=BAR_CSS,
                                 bar=bar(root), theme=theme_links(root), pdf=f"{slug}.pdf"), encoding="utf-8")


def copy(src: Path, dest: str):
    d = SITE / dest
    d.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, d, dirs_exist_ok=True)
    else:
        shutil.copy2(src, d)


EXTRA_DASHBOARD_LINKS = [
    {"title": "Nava PBC: likely financial state", "url": "../decks/nava-financial-state/",
     "description": "Research deck from public sources: federal funding trend, concentration, the 2027 recompete wall, estimated revenue and margins."},
    {"title": "Nava PBC technology spend: a FinOps view", "url": "../decks/nava-technology-spend/",
     "description": "Research deck: what Nava likely spends on cloud, tools and AI, and how contract type changes who pays."},
]


def patch_dashboard():
    out = SITE / "dashboard/index.html"
    html = out.read_text(encoding="utf-8")
    # the dashboard only renders absolute https links; allow same-site relative links too
    html = html.replace("/^https:\\/\\//.test(l.url)", "/^(https:\\/\\/|\\.\\.\\/)/.test(l.url)")
    start = html.index('"links":[') + len('"links":')
    links, end = json.JSONDecoder().raw_decode(html, start)
    extra = [l for l in EXTRA_DASHBOARD_LINKS if l["url"].strip("./").split("/")[-1] not in PRIVATE_DECKS]
    html = html[:start] + json.dumps(links + extra) + html[end:]
    out.write_text(html, encoding="utf-8")


def data_map():
    """The data-flow map page carries its own disclaimer bar; add a back link to it instead of a second bar."""
    src = SRC / "pipeline_map/data_pipeline_map.html"
    if not src.exists():
        return
    html = strip_claude_meta(rewrite_links(src.read_text(encoding="utf-8"), "../"))
    html = html.replace("<b>Interview prep, not Nava's actual systems.</b>", "<b>Independent example, not Nava's actual systems.</b>")
    html = html.replace('<div class="bar"><div class="wrap">',
                        '<div class="bar"><div class="wrap"><a href="../" style="color:inherit;font-weight:800;text-decoration:none;margin-right:12px">&larr; Nava portfolio</a>', 1)
    out = SITE / "data-map" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")


def main():
    page(SRC / "dashboard/finops_dashboard.html", "dashboard", 1)
    patch_dashboard()
    data_map()
    page(SRC / "forecasting/finops_forecast_page.html", "forecast", 1)
    page(SRC / "governance/page/governance.html", "governance", 1)
    deck_from_slides(SRC / "decks/monthly_spend_review/project", "monthly-spend-review")
    deck_from_slides(SRC / "decks/nava_financial_state/project", "nava-financial-state")
    deck_from_single(SRC / "decks/nava_technology_spend_deck.html", "nava-technology-spend")
    # downloadable working files (small ones only)
    dl = "downloads/"
    copy(SRC / "forecasting/finops_budget_forecast_workbook.xlsx", dl + "finops_budget_forecast_workbook.xlsx")
    copy(SRC / "governance/governance_workbook.xlsx", dl + "governance_workbook.xlsx")
    wb = SRC / "reports/finops_spend_workbook.xlsx"
    if wb.exists() and wb.stat().st_size < 5_000_000:
        copy(wb, dl + "finops_spend_workbook.xlsx")
    copy(SRC / "governance/iac", dl + "iac")
    print("built", SITE)


if __name__ == "__main__":
    main()
