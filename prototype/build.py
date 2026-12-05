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
html = html.replace('<link rel="stylesheet" href="/static/styles.css">', "<style>\n" + css + "\n.proto{font-size:12px;font-weight:600;background:rgba(255,255,255,.16);padding:3px 9px;border-radius:999px;white-space:nowrap}\n@media(max-width:760px){.proto{display:none}}\n</style>")
html = html.replace('<small id="appVersion"></small></span></a>', '<small id="appVersion"></small></span></a><span class="proto">Prototype · sample data</span>', 1)
html = html.replace('<script src="/static/app.js"></script>', "<script>\n" + mock + "\n</script>\n<script>\n" + app + "\n</script>")
# the user guide and its pictures, so the Help page works in the single-file prototype
import base64, json as _json
guide = (st / "guide.md").read_text()
whatsnew = (st / "whatsnew.md").read_text()
pics = {f"/static/guide/{f.name}": "data:image/webp;base64," + base64.b64encode(f.read_bytes()).decode()
        for f in sorted((st / "guide").glob("*.webp"))}
guide_js = ("<script>(() => {const G=" + _json.dumps(guide) + ";const W=" + _json.dumps(whatsnew) + ";const P=" + _json.dumps(pics) + ";"
            "const f=window.fetch;window.fetch=(u,o)=>String(u).includes('/static/guide.md')?Promise.resolve(new Response(G,{status:200})):String(u).includes('/static/whatsnew.md')?Promise.resolve(new Response(W,{status:200})):f(u,o);"
            "new MutationObserver(()=>document.querySelectorAll('img[src^=\"/static/guide/\"]').forEach(i=>{const k=i.getAttribute('src');if(P[k])i.src=P[k];}))"
            ".observe(document.documentElement,{subtree:true,childList:true});})();</script>")
html = html.replace("<script>\n" + mock, guide_js + "\n<script>\n" + mock, 1)
(root / "prototype" / "index.html").write_text(html)
print("ok", len(html))
