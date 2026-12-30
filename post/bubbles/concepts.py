"""Draw the message bubble concepts on frames of our own shots.

    python post/bubbles/concepts.py        -> post/bubbles/concepts/*.png

Needs Edge (it draws the page) and the rendered shots in
greensolve/data/real_test_footage. Names and lines are placeholders.
"""
import base64, html, io, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
FOOTAGE = ROOT / "greensolve/data/real_test_footage"
OUT = Path(__file__).resolve().parent / "concepts"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

# head = top of the head (1920 x 1080); a bubble goes above it, or beside it at box
SCENES = [
    ("shot_14/shot_14.mp4", 160, [
        dict(who="pc", name="PlayerOne", text="Do you have a quest for me?", head=(780, 178)),
        dict(who="npc", name="Farmer", text="My cabbages! They are gone!", head=(1480, 190))]),
    ("shot_13/shot_13.mp4", 383, [
        dict(who="pc", name="PlayerOne", text="Is he always just standing there?", head=(595, 178)),
        dict(who="pc2", name="PlayerTwo", text="He sells barrels.", box=(1475, 60), head=(1428, 130), side=True)]),
    ("shot_3/horadric_3.mp4", 194, [
        dict(who="pc2", name="PlayerTwo", text="I have two of these now. Is that bad?", head=(1060, 268))]),
    ("shot_24/shot_24.mp4", 229, [
        dict(who="npc", name="Guard", text="Move along, traveller.", head=(963, 322))]),
]
STYLES = {
    "A_parchment": "A  Parchment",
    "B_mmo_glass": "B  Classic MMO",
    "C_wood_sign": "C  Wooden sign",
    "D_floating_text": "D  Floating text",
    "E_pixel": "E  Pixel bubble",
}


def data_url(img):
    b = io.BytesIO()
    img.save(b, "PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def frame(path, n):
    cap = cv2.VideoCapture(str(FOOTAGE / path))
    cap.set(cv2.CAP_PROP_POS_FRAMES, n)
    ok, img = cap.read()
    if not ok:
        raise SystemExit(f"cannot read frame {n} of {path}")
    return data_url(Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)))


def wrap(text, limit):
    """One line if it fits, else two of about the same length."""
    words = text.split()
    if len(text) <= limit:
        return [text]
    cuts = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
    return list(min(cuts, key=lambda c: max(map(len, c))))


def pixel_text(text, color, shadow=None, scale=3, size=13):
    """Text without smoothing, blown up in whole pixels."""
    font = ImageFont.truetype("C:/Windows/Fonts/tahomabd.ttf", size)
    l, t, r, b = font.getbbox(text)
    img = Image.new("RGBA", (r + 3, size + 5), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.fontmode = "1"
    if shadow:
        d.text((1, 1), text, font=font, fill=shadow)
    d.text((0, 0), text, font=font, fill=color)
    img = img.resize((img.width * scale, img.height * scale), Image.NEAREST)
    return f'<img src="{data_url(img)}" style="display:block">'


def bubble(style, b):
    who, name = b["who"], html.escape(b["name"])
    x, y = b.get("box", (0, 0))
    attr = (f'class="b {style[0]} {who}" data-hx="{b["head"][0]}" data-hy="{b["head"][1]}" '
            f'data-side="{int(b.get("side", False))}" data-style="{style[0]}" data-who="{who}" '
            f'style="left:{x}px;top:{y}px"')
    if style[0] == "D":
        col = {"npc": "#ffff00", "pc": "#ffffff", "pc2": "#5ff2ff"}[who]
        body = "".join(pixel_text(l, col, "#000000", 3, 14) for l in wrap(b["text"], 22))
    elif style[0] == "E":
        col = {"npc": "#a3480f", "pc": "#2358b8", "pc2": "#1c7a45"}[who]
        body = pixel_text(b["name"], col, scale=2) + "".join(
            pixel_text(l, "#1d1a26") for l in wrap(b["text"], 21))
    else:
        body = (f'<div class="n">{name}</div>'
                + "".join(f"<div>{html.escape(l)}</div>" for l in wrap(b["text"], 22)))
    return f'<div {attr}><svg></svg><div class="t">{body}</div></div>'


CSS = """
*{box-sizing:border-box;margin:0} body{background:#15171c;overflow:hidden}
.s{position:absolute;width:1920px;height:1080px;overflow:hidden;transform-origin:0 0;background-size:cover}
.b{position:absolute;white-space:nowrap;text-align:center}
.b svg{position:absolute;left:0;top:0;overflow:visible}
.t{position:relative}
.A .t{font:bold 36px/42px 'Palatino Linotype';color:#3a2413;padding:16px 34px 20px}
.A .n{font-size:25px;line-height:30px;color:#8c2f16}.A.pc .n{color:#28518a}.A.pc2 .n{color:#2d6b3c}
.A svg{filter:drop-shadow(0 6px 5px #0007)}
.B .t{font:32px/40px Verdana;color:#fff;padding:14px 28px 18px;text-shadow:2px 2px 2px #000}
.B .n{font-size:23px;font-weight:bold;line-height:32px;color:#ffd24a}.B.pc .n{color:#6fc0ff}.B.pc2 .n{color:#7fe08a}
.C .t{font:bold 38px/44px Rubik;color:#fff0cf;padding:16px 50px 20px;text-shadow:0 3px 0 #2a1608}
.C .n{font-size:24px;line-height:30px;color:#ffc65c}.C.pc .n{color:#a9d8ff}.C.pc2 .n{color:#b9eeb0}
.C svg{filter:drop-shadow(0 7px 4px #0008)}
.D .t{display:flex;flex-direction:column;align-items:center}
.E .t{padding:14px 30px 8px 33px;display:flex;flex-direction:column;align-items:center}
.lab{position:absolute;font:bold 34px Rubik;color:#fff;background:#15171ce0;padding:10px 20px;left:0;bottom:0}
"""
JS = r"""
for (const b of document.querySelectorAll('.b')) {
  const s=b.dataset.style, npc=b.dataset.who=='npc', side=b.dataset.side=='1';
  const w=b.offsetWidth, h=b.offsetHeight, svg=b.querySelector('svg');
  if (!side) { const gap={A:14,B:20,C:22,D:12,E:14}[s];
    b.style.left=Math.max(20,Math.min(1900-w,b.dataset.hx-w/2))+'px';
    b.style.top=Math.max(12,b.dataset.hy-h-gap)+'px'; }
  else if (s=='D') b.style.left=+b.dataset.hx+10+'px';
  const hx=b.dataset.hx-b.offsetLeft, hy=b.dataset.hy-b.offsetTop;
  svg.setAttribute('width',w); svg.setAttribute('height',h);
  // outline with cut corners c and a tail (half width k) that points at the head
  const shape=(c,k,len=1)=>{
    const m=Math.max(c+k+4,Math.min(w-c-k-4,hx)), v=Math.max(c+k,Math.min(h-c-k,hy));
    const tx=m+(hx-m)*len, ty=h+(hy-h)*len, sx=hx*len;
    let p=`M${c},0 H${w-c} L${w},${c} V${h-c} L${w-c},${h} `;
    p+= side? `H${c} L0,${h-c} V${v+k} L${sx},${v} L0,${v-k} V${c} Z`
            : `H${m+k} L${tx},${ty} L${m-k},${h} H${c} L0,${h-c} V${c} Z`;
    return p; };
  if (s=='A') { const p=shape(18,20,.8), id='c'+Math.random().toString(36).slice(2);
    svg.innerHTML=`<clipPath id="${id}"><path d="${p}"/></clipPath><g clip-path="url(#${id})">
     <rect x="-300" y="-300" width="1500" height="1500" fill="#ecd9a8"/>
     <path d="M0,0H${w}L${w*.55},${h*.45}Z" fill="#f7e9c2"/><path d="M0,0L${w*.55},${h*.45}L0,${h}Z" fill="#f1e0b3"/>
     <path d="M${w},0V${h}L${w*.55},${h*.45}Z" fill="#e4ce98"/></g>
     <path d="${p}" fill="none" stroke="#5b3a1c" stroke-width="6" stroke-linejoin="round"/>`; }
  if (s=='B') { const r=14,k=13,m=Math.max(r+k,Math.min(w-r-k,hx)),v=h/2,tl=20;
    const p=`M${r},0H${w-r}Q${w},0 ${w},${r}V${h-r}Q${w},${h} ${w-r},${h}`+(side?`H${r}Q0,${h} 0,${h-r}V${v+k}L${-tl},${v}L0,${v-k}V${r}Q0,0 ${r},0Z`
      :`H${m+k}L${m},${h+tl}L${m-k},${h}H${r}Q0,${h} 0,${h-r}V${r}Q0,0 ${r},0Z`);
    svg.innerHTML=`<path d="${p}" fill="#0b1020c4" stroke="${npc?'#d8b45a':'#b9c6da'}" stroke-width="3"/>`; }
  if (s=='C') { const n=Math.round(h/46), ph=h/n, cols=['#8a5a30','#7a4d28','#83542c']; let g='';
    const m=Math.max(60,Math.min(w-60,hx));
    g+= side? `<path d="M10,${h/2-20}L-34,${h/2}L10,${h/2+20}Z" fill="#6b4222" stroke="#2c1809" stroke-width="5"/>`
            : `<path d="M${m-24},${h-6}L${m},${h+36}L${m+24},${h-6}Z" fill="#6b4222" stroke="#2c1809" stroke-width="5"/>`;
    for(let i=0;i<n;i++){const a=[0,10,4,8][i%4],e=[6,0,9,3][i%4],y=i*ph;
      g+=`<path d="M${a},${y}H${w-e}L${w-e-5},${y+ph/2}L${w-e},${y+ph}H${a}L${a+5},${y+ph/2}Z" fill="${cols[i%3]}" stroke="#2c1809" stroke-width="5" stroke-linejoin="round"/>
          <path d="M${a+8},${y+6}H${w-e-8}" stroke="#a87242" stroke-width="4"/>`;}
    for(const x of [22,w-38]) g+=`<rect x="${x}" y="-7" width="16" height="${h+14}" fill="#565b63" stroke="#22252a" stroke-width="4"/>
      <rect x="${x+4}" y="6" width="8" height="8" fill="#a9b0ba"/><rect x="${x+4}" y="${h-14}" width="8" height="8" fill="#a9b0ba"/>`;
    svg.innerHTML=g; }
  if (s=='E') { const u=6, W=Math.round(w/u), H=Math.round(h/u), m=Math.max(6,Math.min(W-6,Math.round(hx/u))), v=Math.round(H/2);
    let g=''; const R=(x,y,a,b,c)=>g+=`<rect x="${x*u}" y="${y*u}" width="${a*u}" height="${b*u}" fill="${c}" shape-rendering="crispEdges"/>`;
    const K='#1d1a26', F=npc?'#fff1cf':'#ffffff', D=npc?'#e6c88f':'#c9d3e6';
    R(2,0,W-4,H,K);R(1,1,W-2,H-2,K);R(0,2,W,H-4,K);
    R(2,1,W-4,H-2,F);R(1,2,W-2,H-4,F);R(2,H-2,W-4,1,D);
    if(side){for(let i=0;i<4;i++){R(-i-1,v-3+i,1,1,K);R(-i-1,v+3-i,1,1,K);if(i<3)R(-i-1,v-2+i,1,5-2*i,F);}R(0,v-2,1,5,F);}
    else {for(let i=0;i<4;i++){R(m-3+i,H-1+i,1,1,K);R(m+3-i,H-1+i,1,1,K);if(i<3)R(m-2+i,H-1+i,5-2*i,1,F);}}
    svg.innerHTML=g; }
}
"""


def scene(style, k, x, y, zoom, label=""):
    path, n, bubbles = SCENES[k]
    lab = f'<div class="lab">{label}</div>' if label else ""
    return (f'<div class="s" style="left:{x}px;top:{y}px;transform:scale({zoom});'
            f'background-image:url({FRAMES[k]})">{"".join(bubble(style, b) for b in bubbles)}{lab}</div>')


def shoot(name, body, w, h):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        page = Path(tmp) / "p.html"
        page.write_text(f"<!doctype html><meta charset=utf-8><style>{CSS}</style>{body}"
                        f"<script>{JS}</script>", encoding="utf-8")
        out = OUT / f"{name}.png"
        out.unlink(missing_ok=True)
        subprocess.run([EDGE, "--headless", "--disable-gpu", "--hide-scrollbars",
                        "--force-device-scale-factor=1", f"--user-data-dir={tmp}/u",
                        f"--window-size={w},{h}", f"--screenshot={out}", page.as_uri()],
                       check=True, capture_output=True, timeout=90)
        if not out.exists():
            raise SystemExit(f"Edge made no picture for {name}")
        print(out)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    FRAMES = [frame(p, n) for p, n, _ in SCENES]
    Z, W, H, G = 2 / 3, 1280, 720, 8
    jobs = []
    for style, title in STYLES.items():
        cells = "".join(scene(style, k, (k % 2) * (W + G), (k // 2) * (H + G), Z,
                              title if k == 0 else "") for k in range(4))
        jobs.append((style, cells, 2 * W + G, 2 * H + G))
    cells = "".join(scene(s, 0, (i % 2) * (W + G), (i // 2) * (H + G), Z, t)
                    for i, (s, t) in enumerate(STYLES.items()))
    jobs.append(("overview", cells, 2 * W + G, 3 * H + 2 * G))
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda j: shoot(*j), jobs))
