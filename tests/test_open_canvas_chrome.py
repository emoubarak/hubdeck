"""Open-canvas chrome: headers, sidebars and bottom bars keep spacing and canvas, not divider bars."""
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HUB = (ROOT / "hub.css").read_text()
UI = (ROOT / "ui.css").read_text()
HARNESS = (ROOT / "harness" / "harness.css").read_text()
OVERVIEW = (ROOT / "overview" / "overview.css").read_text()


def parse(css):
    """Return (selector, declarations) for every style rule, including rules nested in @media."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = []
    i, n = 0, len(css)
    while i < n:
        while i < n and css[i] in " \t\r\n;}":
            i += 1
        if i >= n:
            break
        j = i
        while j < n and css[j] not in "{;":
            j += 1
        if j >= n:
            break
        prelude = css[i:j].strip()
        if css[j] == ";":
            i = j + 1
            continue
        depth, k = 1, j + 1
        while k < n and depth:
            if css[k] == "{":
                depth += 1
            elif css[k] == "}":
                depth -= 1
            k += 1
        inner = css[j + 1:k - 1]
        if prelude.startswith(("@media", "@supports")):
            out.extend(parse(inner))
        elif not prelude.startswith("@"):
            out.append((re.sub(r"\s+", " ", prelude), inner))
        i = k
    return out


def rules(css, selector):
    return [body for sel, body in parse(css) if selector in [p.strip() for p in sel.split(",")]]


def decls(body):
    out = {}
    for part in body.split(";"):
        if ":" not in part:
            continue
        prop, value = part.split(":", 1)
        out[prop.strip().lower()] = re.sub(r"\s+", " ", value.strip().lower())
    return out


def is_off(value):
    return value in {"0", "0px", "none", "0 0", "0 0 0", "0 0 0 0", "transparent", "initial", "unset"}


def no_horizontal_divider(css, selector):
    for body in rules(css, selector):
        for prop, value in decls(body).items():
            if prop in {"border-top", "border-bottom", "border-block-start", "border-block-end"}:
                assert is_off(value), f"horizontal divider left on {selector}: {prop}:{value}"


def not_boxed(css, selector):
    for body in rules(css, selector):
        d = decls(body)
        for prop in ("background", "background-color"):
            assert prop not in d or is_off(d[prop]), f"boxed background left on {selector}: {d.get(prop)}"
        for prop in ("border", "border-top", "border-right", "border-bottom", "border-left",
                     "border-block", "border-inline", "border-width"):
            assert prop not in d or is_off(d[prop]), f"box left on {selector}: {prop}:{d[prop]}"
        assert "box-shadow" not in d or is_off(d["box-shadow"]), f"shadow box left on {selector}"


def size(value):
    m = re.match(r"(-?\d+(?:\.\d+)?)px$", value.strip())
    return float(m.group(1)) if m else None


def assert_dot(css, selector, pseudo=False):
    got = rules(css, selector)
    assert got, f"missing dot rule {selector}"
    d = decls(got[0])
    if pseudo:
        assert "content" in d and d["content"] not in {"none", "normal"}, f"{selector} is not a drawn indicator"
    w, h = size(d.get("width", "")), size(d.get("height", ""))
    assert w and h and w == h and w <= 12, f"{selector} is not a small dot: {w}x{h}"
    assert "border-radius" in d, f"{selector} has no dot radius"
    radius = d["border-radius"]
    assert (radius.endswith("%") and float(radius[:-1]) >= 50) or (size(radius) or 0) >= w / 2, f"{selector} is not round"
    bg = d.get("background") or d.get("background-color") or ""
    assert bg and not is_off(bg), f"{selector} has no visible indicator color"


def media_inner(css, query):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    m = re.search(r"@media\s*\(\s*" + query + r"\s*\)\s*\{", css)
    assert m, f"missing @media ({query})"
    depth, k = 1, m.end()
    while k < len(css) and depth:
        if css[k] == "{":
            depth += 1
        elif css[k] == "}":
            depth -= 1
        k += 1
    return css[m.end():k - 1]


def horizontal_padding(value):
    tokens = value.split()
    if not tokens:
        return []
    if len(tokens) == 1:
        tokens = tokens * 4
    elif len(tokens) == 2:
        tokens = [tokens[0], tokens[1], tokens[0], tokens[1]]
    elif len(tokens) == 3:
        tokens = [tokens[0], tokens[1], tokens[2], tokens[1]]
    return [size(tokens[1]) or 0, size(tokens[3]) or 0]


def test_hub_rail_tools_and_tabs_drop_horizontal_dividers():
    for selector in (".tools", ".tabs"):
        no_horizontal_divider(HUB, selector)
    phone = media_inner(HUB, r"max-width\s*:\s*600px")
    rails = [body for sel, body in parse(phone) if ".rail" in sel and "flex-direction:row" in body]
    assert rails
    for body in rails:
        no_horizontal_divider(body, "mobile .rail")


def test_harness_sidebar_footer_categories_and_warning_are_open_canvas():
    for selector in (".foot", ".cat", ".cat header"):
        no_horizontal_divider(HARNESS, selector)
    mobile = media_inner(HARNESS, r"max-width\s*:\s*760px")
    scopes = [body for sel, body in parse(mobile) if sel == ".scopes"]
    assert scopes
    for body in scopes:
        no_horizontal_divider(body, "mobile .scopes")

    not_boxed(HARNESS, ".warn")
    assert_dot(HARNESS, ".warn::before", pseudo=True)
    assert "--warn" in decls(rules(HARNESS, ".warn::before")[0]).get("background", "")


def test_overview_status_and_section_headers_drop_horizontal_dividers():
    for selector in (".status", ".panel.list > h2", ".mstats", ".fold[open] > summary"):
        no_horizontal_divider(OVERVIEW, selector)
    not_boxed(OVERVIEW, ".status")
    phone = media_inner(OVERVIEW, r"max-width\s*:\s*600px")
    for body in (body for sel, body in parse(phone) if sel == ".status"):
        d = decls(body)
        if "padding" in d:
            assert not any(horizontal_padding(d["padding"])), "status stays an open header on mobile"
    assert_dot(OVERVIEW, ".live-dot")


def test_coarse_pointer_touch_targets_and_16px_inputs_are_preserved():
    for css, query in ((UI, r"pointer\s*:\s*coarse"), (HARNESS, r"pointer\s*:\s*coarse"), (OVERVIEW, r"pointer\s*:\s*coarse")):
        inner = media_inner(css, query)
        assert "min-height:44px" in inner.replace(" ", "")
    harness_coarse = media_inner(HARNESS, r"pointer\s*:\s*coarse")
    assert "font-size:16px!important" in harness_coarse.replace(" ", "")
    ui_coarse = media_inner(UI, r"pointer\s*:\s*coarse")
    assert "font-size:16px!important" in ui_coarse.replace(" ", "")
    hub_phone = media_inner(HUB, r"max-width\s*:\s*600px")
    assert "min-height:44px" in hub_phone.replace(" ", "")
    assert "min-width:44px" in hub_phone.replace(" ", "")


def png_size(path):
    with path.open("rb") as f:
        head = f.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", f"not a PNG: {path}"
    return struct.unpack(">II", head[16:24])


def test_open_canvas_checklist_and_screenshots_are_committed():
    notes = (ROOT / "docs" / "open-canvas.md").read_text()
    for name in ("index.html", "hub.css", "ui.css", "harness/", "overview/", "not applicable", "composer"):
        assert name in notes, f"checklist misses {name}"
    views = ("hub", "harness", "overview")
    for view in views:
        for width in (1440, 390):
            for theme in ("light", "dark"):
                shot = ROOT / "docs" / "open-canvas" / f"{view}-{width}-{theme}.png"
                assert shot.is_file(), f"missing screenshot {shot.relative_to(ROOT)}"
                assert png_size(shot)[0] == width, f"wrong width for {shot.name}"
    assert png_size(ROOT / "docs" / "overview.png")[0] == 1400
