"""Bundle the real front end + the sample-data mock into one HTML file for the prototype artifact."""
import pathlib, re
root = pathlib.Path(__file__).resolve().parent.parent
st = root / "app" / "static"
html = (st / "index.html").read_text()
css = (st / "styles.css").read_text()
app = (st / "app.js").read_text()
mock = (root / "prototype" / "mock.js").read_text()
html = re.sub(r'\s*<link rel="manifest"[^>]*>', "", html)
html = re.sub(r'\s*<link rel="(icon|apple-touch-icon)"[^>]*>', "", html)
html = html.replace('<link rel="stylesheet" href="/static/styles.css">', "<style>\n" + css + "\n.proto{font-size:12px;font-weight:600;background:rgba(255,255,255,.16);padding:3px 9px;border-radius:999px;white-space:nowrap}\n@media(max-width:760px){.proto{margin-left:auto}}\n</style>")
html = html.replace('<small id="appVersion"></small></span></a>', '<small id="appVersion"></small></span></a><span class="proto">Prototype · sample data</span>', 1)
html = html.replace('<script src="/static/app.js"></script>', "<script>\n" + mock + "\n</script>\n<script>\n" + app + "\n</script>")
(root / "prototype" / "index.html").write_text(html)
print("ok", len(html))
