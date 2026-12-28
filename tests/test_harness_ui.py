import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
H = ROOT / "harness"
HTML = (H / "index.html").read_text()
CSS = (H / "harness.css").read_text()
JS = (H / "harness.js").read_text()
def toks(t):
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"--([\w-]+)\s*:\s*([^;]+);", t)}
L = toks(CSS.split(':root[data-theme="dark"]')[0])
D = toks(CSS.split(':root[data-theme="dark"]')[1].split("@media")[0])
def lum(h):
    h = h.lstrip('#')
    r, g, b = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    f = lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    return .2126 * f(r) + .7152 * f(g) + .0722 * f(b)
def cr(a,b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + .05) / (min(la, lb) + .05)
def blend(rgba,base):
    r, g, b, a = [float(x) for x in re.findall(r'[\d.]+', rgba)[:4]]
    f = [int(base.lstrip('#')[i:i+2], 16) for i in (0, 2, 4)]
    return '#' + ''.join(f'{round(f[i] * (1 - a) + (r, g, b)[i] * a):02x}' for i in range(3))
def test_contrast():
    for n,t in (("light",L),("dark",D)):
        for bg in ("bg","card","side"):
            for fg in ("fg","mut"):
                assert cr(t[fg],t[bg]) >= 4.5, f"{n} {fg} on {bg}"
        for s,b in (("ok","okb"),("warn","warnb"),("bad","badb"),("run","runb")):
            assert cr(t[s],blend(t[b],t["card"])) >= 4.5, f"{n} {s}"
        assert cr(t["action-ink"],t["action"]) >= 7
        assert cr(t["acc"],t["card"]) >= 4.5
def test_tokens_glyphs_motion():
    for line in CSS.splitlines():
        s = line.strip()
        if not s or s.startswith(("/*","*")) or s.startswith("--") or re.match(r"^--[\w-]+\s*:",s): continue
        if "color-mix" in line: continue
        code = re.sub(r"/\*.*?\*/", "", line)
        assert not re.search(r"(#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\()",code), line
    for m in re.finditer(r"font(?:-size)?\s*:\s*[^;}]*?(\d+(?:\.\d+)?)px",CSS):
        assert float(m.group(1)) >= 12
    assert "uppercase" not in CSS and "font-weight:700" not in CSS.replace(" ","")
    assert "stroke-width:1.6" in CSS and "prefers-reduced-motion" in CSS
    for text in (HTML,CSS,JS):
        assert "—" not in text and " · " not in text
    for ch in "✕‹›▶→✓":
        assert ch not in HTML+JS+CSS
    assert "prefers-reduced-motion" in CSS and "min-height:44px" in CSS
def test_controls_preserved():
    for i in ("q","nav","main","lang","refresh","read","ql","ll"):
        assert f'id="{i}"' in HTML
    for need in ("data.json","fresh.json","hub.theme","Retry","Réessayer","Clear the search","Effacer la recherche"):
        assert need in JS
    for need in ("Show","Hide","Voir","Replier"):
        assert need in CSS
    assert "in-hub" in CSS and "in-hub" in (ROOT / "inhub.js").read_text()
