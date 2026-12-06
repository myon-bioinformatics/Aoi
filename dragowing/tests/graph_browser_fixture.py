"""Temporary graph browser fixture: both existing SVG and Markdown-fence paths."""
from pathlib import Path
import sys
from dragowing import figure_markdown, figure_fence_html, figure_svg, graph_figure

args = dict(nodes=["a", "b", "c"], edges=[["a", "b"], ["a", "b"], ["b", "a"],
            ["a", "a"], ["a", "a"], ["b", "c"]], positions={"a": [0, 0], "b": [3, 0], "c": [3, 2]},
            node_labels={"a": "申請状態ABC123長い日本語ラベル", "b": "審査", "c": "根拠"}, directed=True,
            edge_labels=["requires", "notifies", "refutes", "retry", "audit", "next"])
body = "\n".join(figure_markdown("graph", **args).splitlines()[1:-1])
svg = figure_svg(graph_figure(**args)).decode("utf-8")
fenced = figure_fence_html(body)
page = """<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{margin:8px;font-family:sans-serif}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));gap:8px}section{min-width:0}svg,img{width:100%;height:auto;display:block}</style>
<body><main><section id="svg">""" + svg + """</section><section id="fence">""" + fenced + """</section></main>
<script>
window.addEventListener('load', () => {
  const paths = [...document.querySelectorAll('#svg path[stroke="#7794a0"]')];
  const labels = [...document.querySelectorAll('#svg text')].map(e => e.textContent);
  const img = document.querySelector('#fence img');
  const ok = paths.length === 12 && new Set(paths.map(p => p.getAttribute('d'))).size === 12
    && ['申請状態ABC123長い日本語ラベル','審査','根拠','requires','notifies','refutes','retry','audit','next'].every(l => labels.includes(l))
    && img && img.complete && img.naturalWidth > 0
    && document.documentElement.scrollWidth <= innerWidth;
  document.body.dataset.graphResult = ok ? 'pass' : 'fail';
});
</script></body></html>"""
Path(sys.argv[1]).write_text(page, encoding="utf-8")
