"""Build data_pipeline_map.html: python3 pipeline_map/build_samples.py . (writes samples) then this script."""
import json, sys
from pathlib import Path
here = Path(__file__).parent
samples = json.load(open(sys.argv[1] if len(sys.argv) > 1 else here / "samples.json"))
html = (here / "template.html").read_text().replace("__SAMPLES__", json.dumps(samples).replace("</", "<\\/"))
(here / "data_pipeline_map.html").write_text(html)
print("wrote", here / "data_pipeline_map.html", len(html))
