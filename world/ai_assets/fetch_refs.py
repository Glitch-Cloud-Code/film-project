import json, os, subprocess, time
from io import BytesIO
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REFS = os.path.join(HERE, 'refs')
os.makedirs(REFS, exist_ok=True)

ITEMS = {
 'fruit_apple': ('Apple', 'apple fruit'),
 'fruit_banana': ('Banana', 'banana fruit'),
 'fruit_orange': ('Orange (fruit)', 'orange fruit'),
 'fruit_strawberry': ('Strawberry', 'strawberry fruit'),
 'fruit_grape': ('Grape', 'grapes fruit'),
 'fruit_watermelon': ('Watermelon', 'watermelon fruit'),
 'fruit_lemon': ('Lemon', 'lemon fruit'),
 'fruit_pineapple': ('Pineapple', 'pineapple fruit'),
 'fruit_cherry': ('Cherry', 'cherries fruit'),
 'fruit_coconut': ('Coconut', 'coconut fruit'),
 'veg_carrot': ('Carrot', 'carrot vegetable'),
 'veg_cabbage': ('Cabbage', 'cabbage vegetable'),
 'veg_potato': ('Potato', 'potato vegetable'),
 'veg_onion': ('Onion', 'onion vegetable'),
 'veg_garlic': ('Garlic', 'garlic vegetable'),
 'veg_cucumber': ('Cucumber', 'cucumber vegetable'),
 'veg_radish': ('Radish', 'radish vegetable'),
 'veg_turnip': ('Turnip', 'turnip vegetable'),
 'veg_leek': ('Leek', 'leek vegetable'),
 'veg_pumpkin': ('Pumpkin', 'pumpkin vegetable'),
 'cloth_cloak': ('Cloak', 'cloak clothing'),
 'cloth_tunic': ('Tunic', 'tunic clothing'),
 'cloth_hat': ('Hat', 'hat clothing'),
 'cloth_boot': ('Boot', 'boot footwear'),
 'cloth_glove': ('Glove', 'glove clothing'),
 'cloth_scarf': ('Scarf', 'scarf clothing'),
 'cloth_dress': ('Dress', 'dress clothing'),
 'cloth_robe': ('Robe', 'robe clothing'),
 'cloth_belt': ('Belt (clothing)', 'belt clothing'),
 'cloth_mitten': ('Mitten', 'mitten glove'),
 'tool_hammer': ('Hammer', 'hammer tool'),
 'tool_axe': ('Axe', 'axe tool'),
 'tool_handsaw': ('Handsaw', 'handsaw tool'),
 'tool_chisel': ('Chisel', 'chisel tool'),
 'tool_pliers': ('Pliers', 'pliers tool'),
 'tool_file': ('File (tool)', 'file rasp tool'),
 'tool_awl': ('Awl', 'awl tool'),
 'tool_shovel': ('Shovel', 'shovel tool'),
 'tool_scissors': ('Scissors', 'scissors tool'),
 'tool_needle_thread': ('Needle and thread', 'needle thread sewing'),
}

MAGIC = (b'\x89PNG', b'\xff\xd8', b'RIFF', b'GIF8')

def get_json(url):
    out = subprocess.run(['curl', '-s', '--max-time', '60', url], capture_output=True)
    return json.loads(out.stdout.decode('utf-8'))

def fetch_image(url, path, tries=5):
    for i in range(tries):
        out = subprocess.run(['curl', '-sL', '--max-time', '60', url], capture_output=True)
        data = out.stdout
        if data[:4] in MAGIC or data[:3] == b'\xff\xd8\xff':
            img = Image.open(BytesIO(data)).convert('RGB')
            img.save(path)
            return img.size
        time.sleep(1.5 * (i + 1))
    raise RuntimeError(f'no image from {url} (last status bytes: {out.stdout[:40]!r})')

# 1) wiki page-image thumbs for all titles in one query
titles_q = '|'.join(t for t, _ in ITEMS.values())
url = ('https://en.wikipedia.org/w/api.php?action=query&titles='
       + titles_q.replace(' ', '%20').replace('(', '%28').replace(')', '%29')
       + '&prop=pageimages&piprop=thumbnail&pithumbsize=512&format=json&redirects=1')
data = get_json(url)
pages = data.get('query', {}).get('pages', {})
thumb_by_title = {}
for p in pages.values():
    s = p.get('thumbnail', {}).get('source')
    if s:
        thumb_by_title[p.get('title')] = s

done, missing = [], []
for name, (wt, fallback) in ITEMS.items():
    src = thumb_by_title.get(wt)
    if src:
        try:
            size = fetch_image(src, os.path.join(REFS, name + '.png'))
            print(f'{name}: wiki {size}')
            done.append(name)
            continue
        except Exception as e:
            print(f'{name}: wiki failed ({e}), trying commons')
    # commons fallback
    q = ('https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrsearch='
         + fallback.replace(' ', '%20') + '&gsrnamespace=6&gsrlimit=5&prop=imageinfo&iiprop=url|mime&iiurlwidth=512&format=json')
    try:
        qd = get_json(q)
    except Exception:
        qd = {}
    got = False
    for p in sorted((qd.get('query', {}).get('pages', {}) or {}).values(), key=lambda p: p.get('index', 99)):
        ii = (p.get('imageinfo') or [{}])[0]
        u = ii.get('thumburl') or ii.get('url')
        if not u:
            continue
        try:
            size = fetch_image(u, os.path.join(REFS, name + '.png'))
            print(f'{name}: commons {p.get("title")} {size}')
            done.append(name)
            got = True
            break
        except Exception:
            continue
    if not got:
        missing.append(name)
        print(f'{name}: MISSING')
    time.sleep(0.3)

print(f'DONE {len(done)}/{len(ITEMS)}; MISSING: {missing if missing else "none"}')
