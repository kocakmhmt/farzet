"""Rebuild docs/demo.svg from the real output: PYTHONPATH=src python docs/demo.py"""

import html
import subprocess
import sys
from pathlib import Path

out = subprocess.run([sys.executable, "-m", "farzet", "demo"], check=True,
                     capture_output=True, encoding="utf-8").stdout
lines = ["$ farzet demo", *out.rstrip().splitlines()]
rows = []
for n, line in enumerate(lines):
    kind = {"$": "cmd", "✗": "bad", "✓": "good"}.get(line[:1], "dim" if line[:1] == " " else "txt")
    rows.append(f'<text class="{kind}" x="24" y="{64 + n * 22}" xml:space="preserve">'
                f'{html.escape(line)}</text>')
height = 64 + len(lines) * 22 + 8
Path(__file__).with_name("demo.svg").write_text(f'''\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 {height}" role="img" aria-label="Output of farzet demo">
<style>
text {{ font: 14px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace }}
.txt {{ fill: #d7dce2 }} .dim {{ fill: #98a2ae }} .cmd {{ fill: #fff; font-weight: 700 }}
.bad {{ fill: #ff8078; font-weight: 700 }} .good {{ fill: #6fd68b; font-weight: 700 }}
</style>
<rect width="760" height="{height}" rx="10" fill="#15191e"/>
<circle cx="26" cy="24" r="6" fill="#ff5f57"/><circle cx="46" cy="24" r="6" fill="#febc2e"/><circle cx="66" cy="24" r="6" fill="#28c840"/>
{chr(10).join(rows)}
</svg>
''', encoding="utf-8")
