"""Build web/notes.html (tablet presenter notes with a 5-minute timer) from PRESENTER_NOTES.md."""
import html
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
md = (ROOT / "PRESENTER_NOTES.md").read_text(encoding="utf-8").splitlines()


def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    return t


out, i, title = [], 0, "Presenter notes"
in_ul = in_ol = in_sec = False


def close_lists():
    global in_ul, in_ol
    if in_ul:
        out.append("</ul>")
        in_ul = False
    if in_ol:
        out.append("</ol>")
        in_ol = False


while i < len(md):
    line = md[i].rstrip()
    if line.startswith("# "):
        title = line[2:].strip()
    elif line.startswith("## "):
        close_lists()
        if in_sec:
            out.append("</section>")
        out.append(f"<section><h2>{inline(line[3:])}</h2>")
        in_sec = True
    elif line.startswith("|"):
        close_lists()
        rows = []
        while i < len(md) and md[i].startswith("|"):
            rows.append([c.strip() for c in md[i].strip().strip("|").split("|")])
            i += 1
        i -= 1
        head, body = rows[0], [r for r in rows[2:]]
        out.append("<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead><tbody>")
        for r in body:
            out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
        out.append("</tbody></table>")
    elif re.match(r"^- ", line):
        if in_ol:
            close_lists()
        if not in_ul:
            out.append("<ul>")
            in_ul = True
        out.append(f"<li>{inline(line[2:])}</li>")
    elif re.match(r"^\d+\. ", line):
        if in_ul:
            close_lists()
        if not in_ol:
            out.append("<ol>")
            in_ol = True
        out.append(f"<li>{inline(re.sub(r'^\d+\. ', '', line))}</li>")
    elif line.strip():
        close_lists()
        out.append(f"<p>{inline(line)}</p>")
    else:
        close_lists()
    i += 1
close_lists()
if in_sec:
    out.append("</section>")

page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
:root {{ --bg:#101216; --card:#191c22; --ink:#e9ecf1; --muted:#9aa3af; --line:#2a2f38; --acc:#7cc4ff; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--ink); font:17px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif; }}
header {{ position:sticky; top:0; z-index:5; background:#0b0d10; border-bottom:1px solid var(--line);
  display:flex; align-items:center; gap:12px; padding:10px 16px; flex-wrap:wrap; }}
#clock {{ font:700 44px/1 ui-monospace,Consolas,monospace; font-variant-numeric:tabular-nums; min-width:5.2ch; letter-spacing:1px; }}
#clock.warn {{ color:#ffc857; }} #clock.last {{ color:#ff8a5b; }} #clock.over {{ color:#ff5d6c; }}
#bar {{ flex:1 1 160px; height:10px; background:var(--line); border-radius:5px; overflow:hidden; }}
#fill {{ height:100%; width:100%; background:var(--acc); transition:width .25s linear; }}
button {{ font:600 17px system-ui,sans-serif; padding:10px 18px; border-radius:10px; border:1px solid var(--line);
  background:var(--card); color:var(--ink); cursor:pointer; }}
button#go {{ background:var(--acc); color:#06121c; border-color:var(--acc); min-width:96px; }}
main {{ max-width:900px; margin:0 auto; padding:12px 14px 60px; }}
h1 {{ font-size:20px; color:var(--muted); font-weight:600; margin:10px 2px; }}
section {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:10px 16px 12px; margin:12px 0; }}
h2 {{ font-size:19px; margin:4px 0 8px; color:var(--acc); }}
ul, ol {{ margin:4px 0; padding-left:22px; }} li {{ margin:4px 0; }}
p {{ margin:6px 0; }}
b {{ color:#fff; }}
code {{ background:#0b0d10; padding:1px 5px; border-radius:4px; font-size:15px; }}
table {{ border-collapse:collapse; width:100%; margin:6px 0 8px; font-variant-numeric:tabular-nums; }}
th, td {{ border-bottom:1px solid var(--line); padding:6px 8px; text-align:left; }}
th {{ color:var(--muted); font-weight:600; font-size:15px; }}
</style></head><body>
<header>
  <div id="clock">5:00</div>
  <div id="bar"><div id="fill"></div></div>
  <button id="go">Start</button>
  <button id="reset">Reset</button>
</header>
<main>
<h1>{html.escape(title)}</h1>
{chr(10).join(out)}
</main>
<script>
const TOTAL = 5 * 60 * 1000;
let left = TOTAL, running = false, endAt = 0, lock = null;
const clock = document.getElementById('clock'), fill = document.getElementById('fill'), go = document.getElementById('go');
function fmt(ms) {{
  const over = ms < 0, s = Math.ceil(Math.abs(ms) / 1000);
  return (over ? '+' : '') + Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
}}
function draw() {{
  const ms = running ? endAt - Date.now() : left;
  clock.textContent = fmt(ms);
  clock.className = ms < 0 ? 'over' : ms <= 30000 ? 'last' : ms <= 60000 ? 'warn' : '';
  fill.style.width = Math.max(0, ms / TOTAL * 100) + '%';
  fill.style.background = ms < 0 ? '#ff5d6c' : ms <= 30000 ? '#ff8a5b' : ms <= 60000 ? '#ffc857' : '';
}}
async function wake(on) {{
  try {{
    if (on && 'wakeLock' in navigator) lock = await navigator.wakeLock.request('screen');
    else if (!on && lock) {{ await lock.release(); lock = null; }}
  }} catch (e) {{}}
}}
go.onclick = () => {{
  if (running) {{ left = endAt - Date.now(); running = false; go.textContent = 'Resume'; wake(false); }}
  else {{ endAt = Date.now() + left; running = true; go.textContent = 'Pause'; wake(true); }}
  draw();
}};
document.getElementById('reset').onclick = () => {{ running = false; left = TOTAL; go.textContent = 'Start'; wake(false); draw(); }};
document.addEventListener('visibilitychange', () => {{ if (running && document.visibilityState === 'visible') wake(true); }});
setInterval(draw, 250); draw();
</script>
</body></html>
"""
(ROOT / "web" / "notes.html").write_text(page, encoding="utf-8", newline="\r\n")
print("wrote web/notes.html", len(page), "chars")

# Artifact variant: no html/head/body wrapper, safe-area insets, dark-only look declared.
art = page
art = art.replace('<!doctype html>\n<html lang="en"><head><meta charset="utf-8">\n'
                  '<meta name="viewport" content="width=device-width, initial-scale=1">\n',
                  '<meta name="claude:viewport-fit-sides" content="cover">\n')
art = art.replace("</style></head><body>", "</style>")
art = art.replace("</body></html>", "")
art = art.replace("--acc:#7cc4ff; }}".replace("}}", "}"), "--acc:#7cc4ff; color-scheme:dark; }")
art = art.replace("header { position:sticky; top:0;", "header { position:sticky; top:env(safe-area-inset-top, 0px);")
art = art.replace("padding:10px 16px; flex-wrap:wrap; }",
                  "padding-block:10px; padding-left:max(16px, env(safe-area-inset-left, 0px)); "
                  "padding-right:max(16px, env(safe-area-inset-right, 0px)); flex-wrap:wrap; }\n"
                  "body::before { content:\"\"; position:fixed; inset:0 0 auto; height:env(safe-area-inset-top, 0px); z-index:10; background:#0b0d10; }")
art = art.replace("main { max-width:900px; margin:0 auto; padding:12px 14px 60px; }",
                  "main { max-width:900px; margin:0 auto; padding-block:12px 60px; "
                  "padding-left:max(16px, env(safe-area-inset-left, 0px)); padding-right:max(16px, env(safe-area-inset-right, 0px)); }\n"
                  "section { min-width:0; overflow-x:auto; }")
for must in ("claude:viewport-fit-sides", "color-scheme:dark", "safe-area-inset-top, 0px);", "body::before", "max(16px"):
    assert must in art, must
assert "<html" not in art and "<body" not in art
(ROOT / "solution" / "notes_artifact.html").write_text(art, encoding="utf-8", newline="\r\n")
print("wrote solution/notes_artifact.html", len(art), "chars")
