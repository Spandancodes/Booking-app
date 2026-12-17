"""Build a local gallery only from complete real browser captures."""

import json
import re
from html import escape
from pathlib import Path

folder = Path(".artifacts/phase-3-preview")
entries = json.loads((folder / "captures.json").read_text())
entries.append(
    {
        "name": "Account switch",
        "route": "/saved",
        "description": "The second account cannot see the first account’s saved event.",
        "file": "switched.png",
        "viewport": "Browser default",
    }
)
html = [
    """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Campus discovery walkthrough</title>
<style>body{font:16px system-ui;background:#102c25;color:white;margin:4vw}img{max-width:100%;max-height:75vh}a{color:#d3fb82}article{margin-block:3rem}code{overflow-wrap:anywhere}</style>
<h1>Campus discovery walkthrough</h1><p>Fictional events and accounts. Open a capture at full size.</p>"""
]
for size in ("1440×900", "768×1024", "390×844", "Browser default"):
    subset = [e for e in entries if e["viewport"] == size]
    if len(subset) < (1 if size == "Browser default" else 20):
        raise SystemExit("Missing capture group")
    html.append(f'<a href="#v{size.split()[0]}">{size}</a> &nbsp; ')
    html.append(f'<h2 id="v{size.split()[0]}">{size}</h2>')
    for e in subset:
        file = e["file"]
        if not re.fullmatch(r"(?:[0-9]+-[0-9]+|switched)\.png", file) or not (
            folder / file
        ).read_bytes().startswith(b"\x89PNG\r\n\x1a\n"):
            raise SystemExit("Missing or invalid capture")
        name = escape(e["name"])
        html.append(
            f'<article><h3>{name}</h3><code>{escape(e["route"])}</code><p>{escape(e["description"])}</p><a href="{file}"><img loading="lazy" alt="{name}" src="{file}"></a></article>'
        )
(folder / "index.html").write_text("\n".join(html))
