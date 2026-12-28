#!/usr/bin/env -S uv run -q --with cairosvg python
"""Icon family of the hub's apps: one 512 grid, one gradient per app, white glyph on two levels of depth.
uv run --with cairosvg python icons-src/build.py [out]  (your own glyphs: add entries to APPS)  ->  out/<id>.svg, <id>-{96,192,512}.png, <id>-maskable-{192,512}.png, <id>-apple.png."""
import os
import sys

import cairosvg

S = 'fill="none" stroke="#fff" stroke-linecap="round" stroke-linejoin="round"'
BACK = 'fill="#fff" fill-opacity=".42"'
# id: (top, bottom, glyph). {c} = colour of cut-outs (lower gradient colour)
APPS = {
 "dashboard": ("#7d7aff", "#4a3fd6", f'<rect x="132" y="132" width="72" height="248" rx="26" fill="#fff"/><rect x="220" y="132" width="72" height="168" rx="26" fill="#fff" fill-opacity=".72"/><rect x="308" y="132" width="72" height="108" rx="26" {BACK}/>'),
 "content": ("#ff7a59", "#e5322d", f'<rect x="172" y="122" width="224" height="184" rx="38" {BACK}/><rect x="116" y="172" width="248" height="218" rx="46" fill="#fff"/><path d="M212 235v92q0 14 12 7l74-44q11-8 0-16l-74-45q-12-7-12 6z" fill="{{c}}"/>'),
 "inference": ("#2fd6b5", "#0a8f86", f'<path d="M204 116v40M256 116v40M308 116v40M204 356v40M256 356v40M308 356v40M116 204h40M116 256h40M116 308h40M356 204h40M356 256h40M356 308h40" {S} stroke-opacity=".5" stroke-width="24"/><rect x="148" y="148" width="216" height="216" rx="52" fill="#fff"/><path d="M256 190c8 42 24 58 66 66-42 8-58 24-66 66-8-42-24-58-66-66 42-8 58-24 66-66z" fill="{{c}}"/>'),
 "routines": ("#5fdc6b", "#1d9e46", f'<path d="M368 198A126 126 0 1 0 382 256" {S} stroke-width="34"/><path d="M384 128v74h-74" {S} stroke-width="34"/><path d="M256 190v70l44 30" {S} stroke-opacity=".75" stroke-width="28"/>'),
 "browsie": ("#242428", "#101012", '<defs><radialGradient id="orb" cx="35%" cy="30%" r="70%"><stop offset="0%" stop-color="#ffb36b"/><stop offset="55%" stop-color="#f97316"/><stop offset="100%" stop-color="#c2410c"/></radialGradient></defs><circle cx="256" cy="256" r="176" fill="url(#orb)"/><rect x="195.2" y="211.2" width="35.2" height="80" rx="17.6" fill="#1a1a1c"/><rect x="281.6" y="211.2" width="35.2" height="80" rx="17.6" fill="#1a1a1c"/>'),
 "inventory": ("#ffb340", "#ee7b00", f'<path d="M256 112l134 70-134 70-134-70z" fill="#fff"/><path d="M116 212l124 64v128l-100-52q-24-12-24-40z" fill="#fff" fill-opacity=".72"/><path d="M396 212l-124 64v128l100-52q24-12 24-40z" {BACK}/>'),
 "services": ("#8e9bb3", "#46536b", '<rect x="120" y="128" width="272" height="112" rx="38" fill="#fff"/><rect x="120" y="272" width="272" height="112" rx="38" fill="#fff" fill-opacity=".62"/><circle cx="176" cy="184" r="19" fill="#30d158"/><circle cx="176" cy="328" r="19" fill="#30d158"/><path d="M240 184h92M240 328h92" fill="none" stroke="{c}" stroke-opacity=".5" stroke-width="22" stroke-linecap="round"/>'),
 "phone": ("#c77dff", "#8a2be2", f'<rect x="236" y="152" width="140" height="208" rx="38" {BACK}/><rect x="144" y="112" width="156" height="288" rx="44" fill="#fff"/><path d="M200 152h44" fill="none" stroke="{{c}}" stroke-opacity=".5" stroke-width="18" stroke-linecap="round"/><circle cx="222" cy="350" r="20" fill="{{c}}"/>'),
 "camera": ("#ff6b81", "#d61f45", f'<path d="M196 152l16-24q10-14 28-14h32q18 0 28 14l16 24z" {BACK}/><rect x="108" y="152" width="296" height="228" rx="60" fill="#fff"/><circle cx="256" cy="266" r="72" fill="{{c}}"/><circle cx="256" cy="266" r="38" fill="#fff" fill-opacity=".4"/><circle cx="356" cy="202" r="14" fill="{{c}}"/>'),
 "harness": ("#f0a37c", "#c2552d", f'<path d="M256 112l134 66-134 66-134-66z" fill="#fff"/><path d="M122 256l134 66 134-66" {S} stroke-opacity=".75" stroke-width="32"/><path d="M122 330l134 66 134-66" {S} stroke-opacity=".45" stroke-width="32"/>'),
 "overview": ("#6fd3ff", "#2b8a3e", f'<rect x="120" y="212" width="96" height="180" rx="22" {BACK}/><rect x="208" y="112" width="104" height="280" rx="24" fill="#fff"/><rect x="304" y="232" width="92" height="160" rx="22" fill="#fff" fill-opacity=".72"/><path d="M240 160h40M240 208h40M240 256h40M240 304h40" fill="none" stroke="{{c}}" stroke-opacity=".55" stroke-width="20" stroke-linecap="round"/>'),
 "hub": ("#3a3a44", "#101014", '<rect x="124" y="124" width="120" height="120" rx="36" fill="#7d7aff"/><rect x="268" y="124" width="120" height="120" rx="36" fill="#4cb4ff"/><rect x="124" y="268" width="120" height="120" rx="36" fill="#5fdc6b"/><rect x="268" y="268" width="120" height="120" rx="36" fill="#ffb340"/>'),
}
def svg(a, full=False):
    t, b, g = APPS[a]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{t}"/><stop offset="1" stop-color="{b}"/></linearGradient></defs>'
            f'<rect width="512" height="512" rx="{0 if full else 116}" fill="url(#g)"/>' + g.replace("{c}", b) + '</svg>')
def main(out):
    os.makedirs(out, exist_ok=True)
    def png(src, size, name):
        cairosvg.svg2png(src.encode(), write_to=os.path.join(out, name), output_width=size, output_height=size)
    for a in APPS:
        with open(os.path.join(out, a + ".svg"), "w") as f: f.write(svg(a))
        for n in (96, 192, 512): png(svg(a), n, f"{a}-{n}.png")
        for n in (192, 512): png(svg(a, True), n, f"{a}-maskable-{n}.png")
        png(svg(a, True), 180, a + "-apple.png")
if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "icons-out")
