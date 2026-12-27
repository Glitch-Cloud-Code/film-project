"""Layout, walls and furniture for dungeon.py. Pure Python: a small recipe goes in, meshes and places come out.

Grid of 1 m cells. Rooms and 2 m wide corridors are cells; everything else is rock. Walls, floor and ceiling are
made from the borders of the cells, so there are no gaps. The entrance is in the south, the boss hall is the last room.
"""
import heapq, math, random
from kit_geo import Frame, Mesh

THEMES = {
    "crypt": dict(about="grey stone, coffins, bones", wall="stone:#77756c", floor="cobble:#6a675e", ceiling="stone:#54524b", trim="stone_light:#8f8b7e", rough=0.0, types=["crypt", "crypt", "shrine", "hall", "storage", "library"]),
    "cave": dict(about="rough brown rock, dripstones, glowing mushrooms, pools", wall="gravel:#6b5c4c", floor="earth:#6e5c48", ceiling="gravel:#4b4138", trim="gravel:#7a6a58", rough=.24, types=["cavern", "cavern", "pool", "den", "storage"]),
    "sewer": dict(about="brick vaults, water, pipes", wall="brick:#6e5b4d", floor="cobble:#5a5a50", ceiling="brick:#4a3f37", trim="stone:#6d6b62", rough=0.0, types=["pool", "pool", "storage", "jail", "hall"]),
    "goblin_den": dict(about="cave with wood, camp fires, loot", wall="gravel:#64574a", floor="earth:#64523d", ceiling="gravel:#453c34", trim="wood_dark", rough=.20, types=["barracks", "den", "storage", "jail", "kitchen", "pool"]),
}
ROOMS = {                                                        # (width, depth), height, text
    "entrance": ((6, 7), 4.0, "stairs from above"), "hall": ((10, 9), 4.6, "pillars and banners"), "crypt": ((8, 8), 3.6, "stone coffins"), "shrine": ((8, 9), 4.4, "altar and candles"), "storage": ((6, 5), 3.2, "crates and barrels"),
    "library": ((7, 7), 3.8, "bookcases and a table"), "jail": ((9, 7), 3.2, "cells with bars"), "barracks": ((8, 7), 3.4, "sleeping places"), "kitchen": ((7, 6), 3.4, "camp fire and table"), "den": ((8, 8), 4.0, "camp fire and bones"), "cavern": ((10, 10), 5.0, "dripstones"), "pool": ((9, 9), 4.2, "water"),
    "treasure": ((6, 5), 3.4, "gold, behind the boss"), "boss": ((17, 17), 7.5, "throne hall, 7.5 m high"),
}
CORRIDOR = 3.0


class DungeonError(Exception):
    pass


class Layout:
    def __init__(self, theme="crypt", rooms=8, seed=1, size=None):
        if theme not in THEMES:
            raise DungeonError("there is no theme '%s'. Themes: %s" % (theme, ", ".join(THEMES)))
        want = rooms if isinstance(rooms, list) else None
        if want:
            bad = [r for r in want if r not in ROOMS]
            if bad:
                raise DungeonError("unknown rooms: %s. Rooms: %s" % (", ".join(bad), ", ".join(ROOMS)))
        n = len(want) if want else int(rooms)
        if not 3 <= n <= 24:
            raise DungeonError("a dungeon has 3 to 24 rooms, not %d" % n)
        self.theme = theme; self.t = THEMES[theme]; self.seed = seed; err = ""
        for k in range(60):                                       # another arrangement when one does not work out
            self.rng = random.Random("%s-%s-%s" % (theme, seed, k)); s = (size or 24 + n * 4.2) * (1 + k // 12 * .12)
            try:
                self.attempt(want or self.choose(n), s); return
            except DungeonError as e:
                err = str(e)
        raise DungeonError("no arrangement works: %s. Use fewer rooms or a bigger --size." % err)

    def choose(self, n):
        T = self.t["types"]; k = n - 2 - (n >= 5); base = [T[i % len(T)] for i in range(k)] if k else []; self.rng.shuffle(base); return ["entrance"] + base + (["treasure"] if n >= 5 else []) + ["boss"]

    def attempt(self, types, size):
        rng = self.rng; self.rooms = {}; self.cell = {}; self.link = []; names = []
        types = [t for t in types if t not in ("entrance", "boss", "treasure")]; types = ["entrance", "boss"] + (["treasure"] if "treasure" in self.wanted(types) else []) + types
        for t in types:
            (w, d), h, _ = ROOMS[t]; w, d = (w, d) if t in ("boss", "entrance", "treasure") else (w + rng.randint(-1, 2), d + rng.randint(-1, 2))
            if rng.random() < .5 and t not in ("boss", "entrance", "treasure"):
                w, d = d, w
            for _ in range(250):
                if t == "entrance":
                    x, y = rng.randint(int(-size / 4), int(size / 4)), 0
                elif t == "boss":
                    x, y = rng.randint(int(-size / 3), int(size / 3)) - w // 2, int(size) - d
                elif t == "treasure":
                    b = self.rooms["boss"]; x, y = b["x"] + rng.randint(2, b["w"] - w - 2), b["y"] + b["d"] + 4
                else:
                    x, y = rng.randint(int(-size / 2), int(size / 2) - w), rng.randint(2, int(size) - d - 6)
                if all(x + w + 4 <= r["x"] or r["x"] + r["w"] + 4 <= x or y + d + 4 <= r["y"] or r["y"] + r["d"] + 4 <= y for r in self.rooms.values()):
                    break
            else:
                raise DungeonError("no room for the %s" % t)
            n = t; i = 2
            while n in self.rooms:
                n = "%s%d" % (t, i); i += 1
            self.rooms[n] = dict(name=n, type=t, x=x, y=y, w=w, d=d, h=h, doors=[]); names.append(n)
            for i in range(w):
                for j in range(d):
                    self.cell[(x + i, y + j)] = n
        mid = lambda n: (self.rooms[n]["x"] + self.rooms[n]["w"] / 2, self.rooms[n]["y"] + self.rooms[n]["d"] / 2); D = lambda a, b: math.dist(mid(a), mid(b)); free = [n for n in names if n not in ("boss", "treasure")]; inn = [free[0]]; self.links = []
        while len(inn) < len(free):
            _, a, b = min((D(a, b), a, b) for a in inn for b in free if b not in inn); self.links.append((a, b)); inn.append(b)
        extra = sorted((D(a, b), a, b) for i, a in enumerate(free) for b in free[i + 1:] if (a, b) not in self.links and (b, a) not in self.links and "entrance" not in (a, b))[:max(0, len(free) // 3)]; self.links += [(a, b) for _, a, b in extra]; hops = self.steps("entrance")
        near = sorted((n for n in free if n != "entrance"), key=lambda n: D(n, "boss") - hops.get(n, 0) * 6)[0] if len(free) > 1 else "entrance"; self.links.append((near, "boss"))
        if "treasure" in self.rooms:
            self.links.append(("boss", "treasure"))
        for a, b in self.links:
            self.carve(a, b)
        self.find_doors()
        for n, r in self.rooms.items():
            if not r["doors"]:
                raise DungeonError("the %s has no way in" % n)
        if len(self.reach()) != len(self.cell):
            raise DungeonError("the rooms are not connected")
        hops = self.steps("entrance"); self.depth = hops
        if [set(e) for e in self.real_links()] and any(e == {"boss", n} for e in map(set, self.real_links()) for n in free if n != near):
            raise DungeonError("a second way into the boss hall")

    @staticmethod
    def wanted(t): return ["treasure"] if len(t) >= 2 else []

    def steps(self, a):
        d = {a: 0}; q = [a]
        for n in q:
            for e in self.links:
                if n in e:
                    m = e[1] if e[0] == n else e[0]
                    if m not in d:
                        d[m] = d[n] + 1; q.append(m)
        return d

    def carve(self, a, b):
        """2 m wide way between two rooms, around all others."""
        A, B = self.rooms[a], self.rooms[b]; s = (A["x"] + A["w"] // 2 - 1, A["y"] + A["d"] // 2 - 1); g = (B["x"] + B["w"] // 2 - 1, B["y"] + B["d"] // 2 - 1); block = lambda p: [(p[0] + i, p[1] + j) for i in (0, 1) for j in (0, 1)]; best = {(s, None): 0}; back = {}; h = [(0, 0, s, None)]; n = 0

        def cost(p):
            c = 0
            for q in block(p):
                o = self.cell.get(q)
                if o in (a, b):
                    c += .05; continue
                if o and o != "c":
                    return None
                c += .4 if o == "c" else 1
            for i in range(-1, 3):
                for j in range(-1, 3):
                    o = self.cell.get((p[0] + i, p[1] + j))
                    if o and o != "c":
                        if o not in (a, b):
                            return None
                        c += 1.2 if self.cell.get(p) not in (a, b) else 0
                        if (i in (-1, 2)) and (j in (-1, 2)):
                            c += .8
            return c
        while h:
            c, _, p, d = heapq.heappop(h)
            if p == g:
                k = (p, d); P = [p]
                while k in back:
                    k = back[k]; P.append(k[0])
                for p in P:
                    for q in block(p):
                        self.cell.setdefault(q, "c")
                return
            if c > best.get((p, d), 1e9):
                continue
            for m in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                q = (p[0] + m[0], p[1] + m[1]); e = cost(q)
                if e is None:
                    continue
                e = c + e + (2.5 if d and m != d else 0)
                if e < best.get((q, m), 1e9):
                    best[(q, m)] = e; back[(q, m)] = (p, d); n += 1; heapq.heappush(h, (e, n, q, m))
                    if n > 200000:
                        raise DungeonError("no way from %s to %s" % (a, b))
        raise DungeonError("no way from %s to %s" % (a, b))

    def find_doors(self):
        """Openings between rooms and corridors: middle, width, direction out of the room."""
        for r in self.rooms.values():
            r["doors"] = []; n = r["name"]
            for dx, dy, L in ((0, -1, [(r["x"] + i, r["y"]) for i in range(r["w"])]), (0, 1, [(r["x"] + i, r["y"] + r["d"] - 1) for i in range(r["w"])]), (-1, 0, [(r["x"], r["y"] + i) for i in range(r["d"])]), (1, 0, [(r["x"] + r["w"] - 1, r["y"] + i) for i in range(r["d"])])):
                run = []
                for c in L + [None]:
                    if c and (c[0] + dx, c[1] + dy) in self.cell:
                        run.append(c)
                    elif run:
                        a, b = run[0], run[-1]; r["doors"].append(dict(at=((a[0] + b[0] + 1 + dx) / 2, (a[1] + b[1] + 1 + dy) / 2), out=(dx, dy), wide=len(run), cells=run)); run = []

    def reach(self, start=None):
        s = start or next(iter(self.cell)); seen = {s}; q = [s]
        for x, y in q:
            for p in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if p in self.cell and p not in seen:
                    seen.add(p); q.append(p)
        return seen

    def real_links(self):
        """Which rooms touch the same corridor system, seen from the boss hall."""
        out = []; seen = set()
        for s in [c for c, o in self.cell.items() if o == "c"]:
            if s in seen:
                continue
            q = [s]; seen.add(s); rs = set()
            for x, y in q:
                for p in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    o = self.cell.get(p)
                    if o == "c" and p not in seen:
                        seen.add(p); q.append(p)
                    elif o and o != "c":
                        rs.add(o)
            if rs == {"boss", "treasure"} or "boss" not in rs:
                continue
            out.append(rs)
        return [r for r in out if len(r) == 2]


# ---------------------------------------------------------------- furniture. Front looks at -y, feet at z = 0
O = Frame(); BONE = "plaster:#cfc5a4"; PROPS = {}


def prop(r, light=None, wall=False, flat=False):
    """r: half width. light: (height, power, colour). wall: stands against a wall."""
    def reg(f):
        PROPS[f.__name__] = dict(fn=f, r=r, light=light, wall=wall, flat=flat); return f
    return reg


@prop(.2, (2.0, 80, "#ff9a4a"), True, True)
def torch(m, rng, h): m.box(O, (-.05, -.03, 1.45), (.05, .06, 1.75), "iron"); m.bar(O, (0, -.02, 1.55), (0, -.20, 1.86), .05, .05, "wood_dark"); m.lathe(O.at((0, -.21, 1.84)), [(0, 0), (.065, .02), (.075, .10), (.04, .22), (0, .34)], 6, "fire")


@prop(.45, (1.35, 260, "#ff8a3a"))
def brazier(m, rng, h):
    for i in range(3):
        a = i * 2.094; m.bar(O, (.34 * math.cos(a), .34 * math.sin(a), 0), (.16 * math.cos(a + .5), .16 * math.sin(a + .5), .75), .05, .05, "iron")
    m.lathe(O.at((0, 0, .7)), [(0, 0), (.2, .02), (.36, .22), (.38, .26), (.30, .24), (0, .16)], 8, "iron"); m.lathe(O.at((0, 0, .85)), [(0, 0), (.26, .05), (.16, .32), (0, .62)], 6, "fire")


@prop(.5)
def pillar(m, rng, h): m.box(O, (-.5, -.5, 0), (.5, .5, .3), "stone_light:#8f8b7e"); m.lathe(O, [(0, .3), (.42, .3), (.34, .55), (.34, h - .6), (.46, h - .3), (0, h - .3)], 8, "stone:#8a877b"); m.box(O, (-.5, -.5, h - .3), (.5, .5, h + .05), "stone_light:#8f8b7e")


@prop(.55)
def coffin(m, rng, h):
    m.box(O, (-.5, -1.05, 0), (.5, 1.05, .12), "stone:#6b695f"); m.box(O, (-.42, -.98, .12), (.42, .98, .68), "stone_light:#8c887b"); s = rng.uniform(-.1, .28); F = O.at((s, 0, .68)).turn(rng.uniform(-9, 9)); m.prism(F, [(-.48, 0), (.48, 0), (.48, .08), (.25, .17), (-.25, .17), (-.48, .08)], -1.04, 1.04, "stone_light:#9c988a"); m.box(F, (-.04, -.6, .165), (.04, .5, .20), "stone:#6b695f"); m.box(F, (-.2, -.40, .165), (.2, -.32, .20), "stone:#6b695f")


def bone(m, F, L): m.bar(F, (-L / 2, 0, .03), (L / 2, 0, .03), .035, .035, BONE); [m.box(F, (s * L / 2 - .03, -.045, .005), (s * L / 2 + .03, .045, .06), BONE) for s in (-1, 1)]


def skull(m, F): m.lathe(F, [(0, .02), (.07, .03), (.11, .12), (.10, .20), (.04, .25), (0, .25)], 7, BONE); m.box(F, (-.05, -.12, 0), (.05, -.02, .08), BONE); [m.box(F, (x - .022, -.112, .11), (x + .022, -.08, .155), "iron:#1a1816") for x in (-.04, .04)]


@prop(.45, flat=True)
def bones(m, rng, h): skull(m, O.at((rng.uniform(-.1, .1), -.1, 0)).turn(rng.uniform(-60, 60))); [bone(m, O.at((rng.uniform(-.3, .3), rng.uniform(-.25, .3), .0)).turn(rng.uniform(0, 180)), rng.uniform(.28, .42)) for _ in range(5)]


@prop(.6)
def skull_pile(m, rng, h):
    for k, (n, r) in enumerate(((8, .42), (5, .24), (1, 0))):
        for i in range(n):
            a = 2 * math.pi * i / n + k * .4; skull(m, O.at((r * math.cos(a), r * math.sin(a), k * .19)).turn(math.degrees(a) + 90 + rng.uniform(-25, 25)))
    m.lathe(O, [(0, 0), (.42, 0), (.2, .22), (0, .38)], 7, BONE)


@prop(.45, wall=True)
def chest(m, rng, h):
    m.box(O, (-.42, -.27, 0), (.42, .27, .38), "planks", "x"); m.prism(O.turn(90), [(-.27, .38), (.27, .38), (.25, .50), (.13, .58), (-.13, .58), (-.25, .50)], -.42, .42, "planks"); [m.box(O, (x - .035, -.285, 0), (x + .035, .285, .40), "iron") for x in (-.3, .3)]; m.box(O, (-.06, -.30, .28), (.06, -.26, .44), "gold")


@prop(.7)
def gold(m, rng, h):
    m.lathe(O, [(0, 0), (.62, 0), (.44, .14), (.18, .30), (0, .36)], 9, "gold")
    for i in range(16):
        a, r = rng.uniform(0, 6.28), rng.uniform(.4, .85); m.lathe(O.at((r * math.cos(a), r * math.sin(a), 0)), [(0, 0), (.05, 0), (.05, .02), (0, .02)], 6, "gold")
    F = O.at((.15, -.1, .30)).turn(25, "x"); m.lathe(F, [(0, 0), (.09, 0), (.02, .06), (.02, .13), (.09, .20), (.10, .30), (0, .22)], 8, "gold:#e0b838")


@prop(.42)
def crate(m, rng, h):
    s = rng.uniform(.32, .40); m.box(O, (-s, -s, 0), (s, s, 2 * s), "planks"); e = s + .02
    for x in (-1, 1):
        for y in (-1, 1):
            m.box(O, (x * e - .05, y * e - .05, 0), (x * e + .05, y * e + .05, 2 * s + .02), "wood_dark")


@prop(.38)
def barrel(m, rng, h): m.lathe(O, [(0, 0), (.27, 0), (.34, .28), (.34, .52), (.27, .80), (.24, .80), (.24, .77), (0, .77)], 9, "planks"); [m.lathe(O, [(.30, z), (.345, z), (.35, z + .05), (.30, z + .05)], 9, "iron") for z in (.12, .60)]


@prop(.3)
def pot(m, rng, h): m.lathe(O, [(0, 0), (.14, 0), (.25, .18), (.22, .36), (.12, .46), (.16, .52), (.12, .52), (0, .40)], 8, "clay")


@prop(.75, wall=True)
def bookcase(m, rng, h):
    m.box(O, (-.7, -.05, 0), (.7, .2, 2.1), "wood_dark"); [m.box(O, (x - .04, -.25, 0), (x + .04, .2, 2.1), "wood_dark") for x in (-.7, .7)]
    for z in (.05, .55, 1.05, 1.55, 2.06):
        m.box(O, (-.7, -.25, z), (.7, .1, z + .05), "wood_mid", "x"); x = -.62
        while z < 2 and x < .55:
            w = rng.uniform(.05, .10)
            if rng.random() < .8:
                m.box(O, (x, -.2, z + .05), (x + w, .0, z + rng.uniform(.30, .42)), "cloth:" + rng.choice(["#7a2a24", "#2f4a6a", "#3f5a34", "#6a5430"]))
            x += w + .01


@prop(.8)
def table(m, rng, h): m.box(O, (-.8, -.4, .70), (.8, .4, .78), "planks", "x"); [m.box(O, (x - .05, y - .05, 0), (x + .05, y + .05, .70), "wood_dark") for x in (-.68, .68) for y in (-.3, .3)]; m.lathe(O.at((rng.uniform(-.4, .4), .1, .78)), [(0, 0), (.10, 0), (.05, .04), (.035, .05), (.035, .2), (0, .2)], 6, "plaster:#e8dcc0"); m.lathe(O.at((rng.uniform(-.5, .5), -.15, .78)), [(0, 0), (.13, .01), (.17, .06), (.13, .05), (0, .03)], 8, "clay")


@prop(.5, flat=True)
def bedroll(m, rng, h): c = rng.choice(["#6a5a3c", "#5a4a3a", "#4f5a38"]); m.box(O, (-.42, -.95, 0), (.42, .95, .10), "cloth:" + c); m.box(O, (-.44, -.95, .08), (.44, .35, .16), "cloth:" + rng.choice(["#7a3a2c", "#4a5a3a", "#5c4a6a"])); m.box(O, (-.3, .55, .09), (.3, .9, .22), "cloth:#a89a78")


@prop(.7, (.7, 150, "#ff8436"))
def campfire(m, rng, h):
    for i in range(9):
        a = i * .698; F = O.at((.5 * math.cos(a), .5 * math.sin(a), 0)).turn(math.degrees(a)); s = rng.uniform(.09, .14); m.box(F, (-s, -s, 0), (s, s, s * 1.4), "stone")
    for i in range(5):
        a = i * 1.257; m.bar(O, (.36 * math.cos(a), .36 * math.sin(a), .04), (0, 0, .40), .09, .09, "wood_dark")
    m.lathe(O.at((0, 0, .08)), [(0, 0), (.22, .06), (.16, .34), (0, .72)], 6, "fire")


@prop(1.0, (1.5, 40, "#ffd890"))
def altar(m, rng, h):
    m.box(O, (-1.1, -.65, 0), (1.1, .65, .15), "stone:#6b695f"); m.box(O, (-.9, -.45, .15), (.9, .45, .95), "stone_light:#8f8b7e"); m.box(O, (-1, -.55, .95), (1, .55, 1.08), "stone_light:#a5a192"); m.box(O, (-.3, -.57, .45), (.3, .57, 1.095), "cloth:#6a1a1a")
    for x in (-.8, -.65, .7):
        z = rng.uniform(.14, .3); m.lathe(O.at((x, .1, 1.08)), [(0, 0), (.045, 0), (.045, z), (0, z)], 6, "plaster:#e8dcc0"); m.lathe(O.at((x, .1, 1.08 + z)), [(0, 0), (.022, .03), (0, .09)], 5, "fire")
    skull(m, O.at((0, 0, 1.095)))


@prop(1.4)
def throne(m, rng, h):
    m.box(O, (-1.15, -.9, 0), (1.15, .9, 1.05), "stone:#5a584f"); m.box(O, (-1.25, .45, 0), (1.25, 1.0, 3.4), "stone:#5a584f"); m.prism(O, [(-1.25, 3.4), (1.25, 3.4), (.9, 4.0), (.45, 3.8), (0, 4.5), (-.45, 3.8), (-.9, 4.0)], .5, .95, "stone:#4e4c44"); [m.box(O, (x - .22, -.9, 1.05), (x + .22, .5, 1.75), "stone_light:#77746a") for x in (-1, 1)]; m.box(O, (-.75, -.88, 1.05), (.75, .5, 1.16), "cloth:#7a1f1f"); [skull(m, O.at((x, -.7, 1.75))) for x in (-1, 1)]
    for x in (-1.25, 1.25):
        m.lathe(O.at((x, .7, 3.35)), [(.14, 0), (.09, .5), (0, 1.1)], 5, BONE)


@prop(.7)
def rubble(m, rng, h):
    for i in range(7):
        s = rng.uniform(.10, .30); F = O.at((rng.uniform(-.5, .5), rng.uniform(-.5, .5), -.03)).turn(rng.uniform(0, 90)).turn(rng.uniform(-20, 20), "x"); m.box(F, (-s, -s * .8, 0), (s, s * .8, s * 1.1), "stone")


@prop(.5)
def dripstone(m, rng, h): t = rng.uniform(.9, 1.9); m.lathe(O, [(0, 0), (.42, 0), (.26, t * .3), (.14, t * .65), (0, t)], 6, "gravel:#7a6a58"); m.lathe(O.at((.42, .15, 0)), [(0, 0), (.22, 0), (.10, .35), (0, .6)], 5, "gravel:#7a6a58"); u = rng.uniform(.7, 1.4); m.lathe(O.at((0, 0, h - u)), [(0, 0), (.13, u * .4), (.36, u + .15), (0, u + .15)], 6, "gravel:#6b5c4c")


@prop(.35, (.5, 14, "#5ad8c0"))
def mushrooms(m, rng, h):
    for i in range(4):
        a, r, t = rng.uniform(0, 6.28), rng.uniform(.05, .28), rng.uniform(.16, .45); F = O.at((r * math.cos(a), r * math.sin(a), 0)); m.lathe(F, [(0, 0), (.035, 0), (.028, t), (0, t)], 5, "plaster:#cfd8c8"); m.lathe(F.at((0, 0, t - .02)), [(0, 0), (t * .42, 0), (t * .30, t * .25), (0, t * .36)], 7, "fire:#4ac8b0")


@prop(.5, wall=True, flat=True)
def banner(m, rng, h): z = min(h - .4, 3.6); c = "#7a1f1f"; m.bar(O, (-.55, -.1, z), (.55, -.1, z), .06, .06, "wood_dark"); m.prism(O, [(-.45, z), (.45, z), (.45, z - 1.7), (0, z - 2.1), (-.45, z - 1.7)], -.13, -.10, "cloth:" + c); m.prism(O, [(-.16, z - .6), (.16, z - .6), (.12, z - 1.0), (0, z - 1.2), (-.12, z - 1.0)], -.15, -.12, BONE)


@prop(.4, wall=True, flat=True)
def chains(m, rng, h):
    for x in (-.25, .25):
        m.box(O, (x - .06, -.05, 1.9), (x + .06, .05, 2.05), "iron")
        for i in range(6):
            z = 1.85 - i * .13; w = (.045, .015) if i % 2 else (.015, .045); m.box(O, (x - w[0], -.08 - w[1], z - .07), (x + w[0], -.08 + w[1], z + .07), "iron")
        m.box(O, (x - .08, -.14, 1.0), (x + .08, -.03, 1.08), "iron")


@prop(.5, wall=True, flat=True)
def pipe(m, rng, h): m.lathe(O.at((0, .1, 1.1)).turn(90, "x"), [(.34, 0), (.34, .45), (.42, .45), (.42, .55), (.30, .55), (.30, 0)], 10, "iron:#5a4a3c"); m.box(O, (-.18, -.42, .02), (.18, -.36, .95), "water:#4f6a3c")


def bars(m, x0, x1, h):
    """Iron bars along x at y = 0."""
    for z in (.1, 1.2, h - .15):
        m.box(O, (x0, -.03, z - .04), (x1, .03, z + .04), "iron", "x")
    n = max(2, round((x1 - x0) / .2))
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n; m.box(O, (x - .022, -.022, 0), (x + .022, .022, h), "iron")


def stairs(m, h):
    """2.4 m wide steps up to a wooden door. Bottom at y = 0, goes to +y."""
    n = 10
    for i in range(n):
        m.box(O, (-1.2, i * .3, 0), (1.2, n * .3 + 1.0, (i + 1) * .2), "stone_light:#8f8b7e")
    for x in (-1.35, 1.35):
        m.prism(O.at((x, 0, 0)).turn(90), [(0, 0), (n * .3 + 1.0, 0), (n * .3 + 1.0, 2.35), (n * .3, 2.35), (0, .45)], -.15, .15, "stone:#77756c")
    m.box(O, (-.75, n * .3 + .92, 2.0), (.75, n * .3 + 1.0, min(h - .05, 3.9)), "planks"); [m.box(O, (-.75, n * .3 + .88, z), (.75, n * .3 + .93, z + .09), "iron", "x") for z in (2.35, 3.3)]


# ---------------------------------------------------------------- the whole dungeon
class Dungeon:
    def __init__(self, spec):
        self.L = Layout(spec.get("theme", "crypt"), spec.get("rooms", 8), spec.get("seed", 1), spec.get("size")); self.spec = spec; self.t = self.L.t; self.lib = {}
        for k in range(20):                                       # furniture again when it blocks a room
            self.rng = random.Random("props-%s-%s" % (spec.get("seed", 1), k)); self.place = []; self.lights = []; self.marks = {}; self.busy = set(); self.pools = set(); self.fixed = []; self.monsters = []
            for r in self.L.rooms.values():
                self.furnish(r)
            self.corridors()
            if not self.closed():
                break
        else:
            raise DungeonError("furniture blocks the way to: %s. Use another --seed." % ", ".join(self.closed()))
        self.shell()

    def closed(self):
        """Places that nobody can walk to from the entrance."""
        f = lambda p: (math.floor(p[0]), math.floor(p[1])); free = set(self.L.cell) - self.busy - self.pools; q = [f(self.marks["entrance"])]; seen = set(q)
        for x, y in q:
            for p in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if p in free and p not in seen:
                    seen.add(p); q.append(p)
        return [k for k, v in self.marks.items() if f(v) not in seen]

    def h(self, c): o = self.L.cell[c]; return CORRIDOR if o == "c" else self.L.rooms[o]["h"]

    def warp(self, p):
        """Rough rock: every corner moves by an amount that depends only on its place."""
        k = self.t["rough"]
        if not k:
            return p
        r = random.Random("%.2f %.2f %.2f %s" % (*p, self.L.seed)); f = 1 if p[2] > .01 else .35; up = 0 if abs(p[2]) < .01 else r.uniform(-k, k) * .8; return (p[0] + r.uniform(-k, k) * f, p[1] + r.uniform(-k, k) * f, p[2] + (r.uniform(0, .04) if abs(p[2]) < .01 else up))

    def shell(self):
        C = self.L.cell; W, F, T = Mesh(), Mesh(), Mesh(); w = self.warp; t = self.t
        quad = lambda m, P, uv, mat, n: m.face(O, [w(p) for p in P], uv, mat, n)
        for (x, y) in C:
            sq = [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)]; h = self.h((x, y)); z = -.55 if (x, y) in self.pools else 0
            quad(F, [(*p, z) for p in sq], sq, t["floor"] if not z else "gravel:#4a4a40", (0, 0, 1)); quad(T, [(*p, h) for p in sq], sq, t["ceiling"], (0, 0, -1))
            for dx, dy, a, b in ((0, -1, (x, y), (x + 1, y)), (1, 0, (x + 1, y), (x + 1, y + 1)), (0, 1, (x + 1, y + 1), (x, y + 1)), (-1, 0, (x, y + 1), (x, y))):
                o = (x + dx, y + dy); u0 = a[0] + a[1]; u1 = b[0] + b[1]; inward = (-dx, -dy, 0)
                if z and o in C and o not in self.pools:
                    F.face(O, [(*a, z), (*b, z), (*b, .03), (*a, .03)], [(u0, 0), (u1, 0), (u1, .6), (u0, .6)], t["trim"], inward)
                lo = self.h(o) if o in C else 0
                if lo >= h:
                    continue
                n = max(1, round((h - lo) / 1.25)); Z = [lo + (h - lo) * i / n for i in range(n + 1)]
                for z0, z1 in zip(Z, Z[1:]):
                    quad(W, [(*a, z0), (*b, z0), (*b, z1), (*a, z1)], [(u0, z0), (u1, z0), (u1, z1), (u0, z1)], t["wall"], inward)
                if o not in C:                                    # top edge, seen when the ceiling is hidden
                    k = .35; W.face(O, [w((*a, h)), w((*b, h)), (b[0] + dx * k + (dy != 0) * 0, b[1] + dy * k, h), (a[0] + dx * k, a[1] + dy * k, h)], [(0, 0), (1, 0), (1, k), (0, k)], "stone:#2c2a27", (0, 0, 1))
        self.meshes = [dict(name="walls", **W.pack()), dict(name="floor", **F.pack()), dict(name="ceiling", **T.pack())]
        if self.pools:
            P = Mesh(); [P.face(O, [(x, y, -.14), (x + 1, y, -.14), (x + 1, y + 1, -.14), (x, y + 1, -.14)], [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)], "water:#3f6a5c" if self.L.theme == "sewer" else "water", (0, 0, 1)) for x, y in self.pools]; self.meshes.append(dict(name="water", **P.pack()))
        A = Mesh()                                               # frames in the openings
        for r in self.L.rooms.values():
            for d in r["doors"]:
                a = math.degrees(math.atan2(d["out"][1], d["out"][0])) - 90; G = O.at((*d["at"], 0)).turn(a); w2 = d["wide"] / 2; hh = CORRIDOR
                if self.t["rough"]:
                    for s in (-1, 1):
                        A.bar(G, (s * (w2 - .02), .1, -.1), (s * (w2 - .12), .1, hh - .15), .26, .26, "wood_dark")
                    A.bar(G, (-w2 - .2, .1, hh - .2), (w2 + .2, .1, hh - .2), .28, .28, "wood_dark")
                else:
                    for s in (-1, 1):
                        A.box(G, (s * w2 - .16 * (s > 0) - .04 * (s < 0), -.18, 0), (s * w2 + .04 * (s > 0) + .16 * (s < 0), .22, hh - .3), self.t["trim"])
                    A.box(G, (-w2 - .04, -.18, hh - .3), (w2 + .04, .22, hh + .02), self.t["trim"], "x")
                if r["type"] == "boss":                           # raised gate
                    H = Mesh(); bars(H, -w2 + .15, w2 - .15, .9); [A.face(G.at((0, 0, hh - 1.0)), P, U, m, tuple(1e-3 for _ in range(3))) if False else A.f.append(([G.at((0, 0, hh - 1.0)).p(p) for p in P], U, m)) or A.tag.append(0) for P, U, m in H.f]
        if A.f:
            self.meshes.append(dict(name="frames", **A.pack()))
        for n, fn in self.fixed:
            m = Mesh(); fn(m); self.meshes.append(dict(name=n, at=None, **m.pack()))

    # ------------------------------------------------ placing
    def put(self, kind, x, y, rot=0.0, h=0.0, z=0.0, light=True):
        p = PROPS[kind]; v = self.rng.randrange(3); key = "%s_%d" % (kind, v) if kind not in ("pillar", "dripstone", "banner") else "%s_%d_%d" % (kind, v, round(h * 10))
        if key not in self.lib:
            m = Mesh(); p["fn"](m, random.Random(key), h); self.lib[key] = m.pack()
        self.place.append(dict(kind=kind, mesh=key, at=(round(x, 3), round(y, 3), z), rot=rot))
        if p["light"] and light:
            a = math.radians(rot); q = .25 if kind == "torch" else 0; self.lights.append(dict(at=(x + math.sin(a) * q, y - math.cos(a) * q, z + p["light"][0]), power=p["light"][1], color=p["light"][2], kind=kind))
        if not p["flat"]:
            for i in range(math.floor(x - p["r"] + .08), math.floor(x + p["r"] - .08) + 1):
                for j in range(math.floor(y - p["r"] + .08), math.floor(y + p["r"] - .08) + 1):
                    self.busy.add((i, j))

    def ok(self, r, cells):
        """Free cells inside, and afterwards every door still reaches the middle and the others."""
        near = {(c[0] + i * d["out"][0] * -1 + k * d["out"][1], c[1] + i * d["out"][1] * -1 + k * d["out"][0]) for d in r["doors"] for c in d["cells"] for i in (0, 1) for k in (-1, 0, 1)}
        if any(self.L.cell.get(c) != r["name"] or c in self.busy or c in near or c in self.pools for c in cells):
            return False
        bad = self.busy | set(cells) | self.pools; s = r["doors"][0]["cells"][0]; seen = {s}; q = [s]
        for x, y in q:
            for p in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if self.L.cell.get(p) == r["name"] and p not in bad and p not in seen:
                    seen.add(p); q.append(p)
        return all(d["cells"][0] in seen for d in r["doors"]) and len(seen) > .3 * r["w"] * r["d"]

    def cells(self, x, y, rx, ry): return [(i, j) for i in range(math.floor(x - rx + .08), math.floor(x + rx - .08) + 1) for j in range(math.floor(y - ry + .08), math.floor(y + ry - .08) + 1)]

    def along(self, r, kind, n, gap=.35, deep=None):
        """n things with their backs to random walls."""
        p = PROPS[kind]; done = 0
        for _ in range(n * 25):
            if done == n:
                break
            s = self.rng.choice([(0, 1), (0, -1), (1, 0), (-1, 0)]); w = p["r"]; k = (deep or min(w, .5)) + (.02 if not self.t["rough"] else .16); L = r["w"] if s[1] else r["d"]
            if L < 2 * w + .6:
                continue
            u = self.rng.uniform(w + .2, L - w - .2); x, y = (r["x"] + u, r["y"] + (r["d"] - k if s[1] > 0 else k)) if s[1] else (r["x"] + (r["w"] - k if s[0] > 0 else k), r["y"] + u); C = self.cells(x, y, w if s[1] else k, k if s[1] else w)
            if self.ok(r, C) and all(math.dist((x, y), q["at"][:2]) > w + PROPS[q["kind"]]["r"] + gap - .3 for q in self.place if q["kind"] != "torch"):
                self.put(kind, x, y, {(0, 1): 0, (0, -1): 180, (1, 0): -90, (-1, 0): 90}[s]); self.busy |= set(C); done += 1

    def inside(self, r, kind, n, edge=1.6, rot=None):
        p = PROPS[kind]; done = 0
        for _ in range(n * 25):
            if done == n:
                break
            x, y = self.rng.uniform(r["x"] + edge, r["x"] + r["w"] - edge), self.rng.uniform(r["y"] + edge, r["y"] + r["d"] - edge); C = self.cells(x, y, p["r"], p["r"])
            if self.ok(r, C) and all(math.dist((x, y), q["at"][:2]) > p["r"] + PROPS[q["kind"]]["r"] + .3 for q in self.place):
                self.put(kind, x, y, self.rng.uniform(0, 360) if rot is None else rot, r["h"]); done += 1

    def torches(self, r, every=4.5):
        k = .06 if not self.t["rough"] else .20
        for s, L in (((0, 1), r["w"]), ((0, -1), r["w"]), ((1, 0), r["d"]), ((-1, 0), r["d"])):
            n = max(1, round(L / every))
            for i in range(n):
                u = L * (i + .5) / n; x, y = (r["x"] + u, r["y"] + (r["d"] - k if s[1] > 0 else k)) if s[1] else (r["x"] + (r["w"] - k if s[0] > 0 else k), r["y"] + u)
                if all(math.dist((x, y), d["at"]) > d["wide"] / 2 + .5 for d in r["doors"]) and all(math.dist((x, y), q["at"][:2]) > .75 or not PROPS[q["kind"]]["wall"] for q in self.place) and not (r["type"] == "entrance" and s == (0, -1)):
                    self.put("torch", x, y, {(0, 1): 0, (0, -1): 180, (1, 0): -90, (-1, 0): 90}[s])

    def furnish(self, r):
        t, rng = r["type"], self.rng; cx, cy = r["x"] + r["w"] / 2, r["y"] + r["d"] / 2; rough = self.t["rough"]; mark = (cx, cy); mon = None
        if t == "entrance":
            self.fixed.append(("entrance_stairs", lambda m, G=O.at((cx, r["y"] + 3.6 + .3, 0)).turn(180), h=r["h"]: self.moved(m, G, lambda k: stairs(k, h)))); self.busy |= set(self.cells(cx, r["y"] + 1.95, 1.5, 1.95)); self.lights.append(dict(at=(cx, r["y"] + 1.0, r["h"] - .5), power=60, color="#cfe0ff", kind="day")); mark = (cx, r["y"] + 5.2); self.inside(r, "rubble", 1, 1.0)
        elif t == "boss":
            n = r["d"]; south = r["doors"][0]["out"]; self.fixed.append(("dais", lambda m, x=cx, y=r["y"] + n - 2.7: [m.box(O, (x - 3.5 + i * .6, y - 2.4 + i * .5, 0), (x + 3.5 - i * .6, y + 2.5 - i * .3, .2 * (i + 1)), "stone_light:#77746a") for i in (0, 1)])); a = [d for d in r["doors"] if d["out"] == (0, 1)]
            tx = cx if not any(abs(d["at"][0] - cx) < 3 for d in a) else cx + (3.8 if sum(d["at"][0] for d in a) / len(a) < cx else -3.8)
            if tx != cx:
                self.fixed.pop(); self.fixed.append(("dais", lambda m, x=tx, y=r["y"] + n - 2.7: [m.box(O, (x - 2.6 + i * .5, y - 2.0 + i * .4, 0), (x + 2.6 - i * .5, y + 2.5 - i * .3, .2 * (i + 1)), "stone_light:#77746a") for i in (0, 1)]))
            self.put("throne", tx, r["y"] + n - 1.9, 0, z=.4); self.busy |= set(self.cells(tx, r["y"] + n - 2.0, 2.2, 1.9))
            for x in (cx - 5, cx + 5):
                for y in (cy - 4.5, cy, cy + 4.5):
                    if self.ok(r, self.cells(x, y, .5, .5)):
                        self.put("pillar" if not rough else "dripstone", x, y, 0, r["h"])
            for x, y in ((tx - 2.9, r["y"] + n - 5.6), (tx + 2.9, r["y"] + n - 5.6), (cx - 6.8, r["y"] + 1.6), (cx + 6.8, r["y"] + 1.6), (cx - 6.9, cy + 2.2), (cx + 6.9, cy + 2.2)):
                if self.ok(r, self.cells(x, y, .5, .5)):
                    self.put("brazier", x, y)
            self.along(r, "skull_pile", 3, deep=.65); self.along(r, "banner", 4, deep=.05) if not rough else None; self.inside(r, "bones", 6, 2); mark = (cx, cy - 1.0); self.marks["throne"] = (tx, r["y"] + n - 5.4, 0); mon = ("boss", 1)
        elif t == "treasure":
            self.inside(r, "gold", 3, 1.2); self.along(r, "chest", 3)
        elif t == "hall":
            for x in (cx - r["w"] * .25, cx + r["w"] * .25):
                for y in (cy - r["d"] * .22, cy + r["d"] * .22):
                    if self.ok(r, self.cells(x, y, .5, .5)):
                        self.put("pillar", x, y, 0, r["h"])
            self.along(r, "banner", 3, deep=.05); self.along(r, "pot", 2); mon = ("goblin", 2)
        elif t == "crypt":
            N = 0
            for x in ([cx - r["w"] * .27, cx + r["w"] * .27] if r["w"] >= 7 else [cx]):
                for y in ([cy - r["d"] * .24, cy + r["d"] * .24] if r["d"] >= 7 else [cy]):
                    C = self.cells(x, y, .55, 1.1)
                    if self.ok(r, C):
                        self.put("coffin", x, y); self.busy |= set(C); N += 1
            self.inside(r, "bones", 2, 1); self.along(r, "pot", 2)
        elif t == "shrine":
            y = r["y"] + r["d"] - 1.5; C = self.cells(cx, y, 1.1, .7)
            if self.ok(r, C):
                self.put("altar", cx, y); self.busy |= set(C)
            else:
                self.inside(r, "altar", 1, 1.6, 0)
            for x in (cx - r["w"] * .33, cx + r["w"] * .33):
                if self.ok(r, self.cells(x, cy, .45, .45)):
                    self.put("brazier", x, cy)
            self.along(r, "banner", 2, deep=.05)
        elif t == "library":
            self.along(r, "bookcase", 4, deep=.25); self.inside(r, "table", 1, 1.8, 0)
        elif t == "storage":
            self.along(r, "crate", 4, 0); self.along(r, "barrel", 4, 0); self.along(r, "pot", 1); self.along(r, "chest", 1)
        elif t == "jail":
            self.jail(r); mon = ("goblin", 1)
        elif t == "barracks":
            self.along(r, "bedroll", 4, .5, deep=1.05); self.inside(r, "table", 1, 1.8, 0); self.along(r, "barrel", 2); mon = ("goblin", 3)
        elif t == "kitchen":
            self.inside(r, "campfire", 1, 2.2); self.inside(r, "table", 1, 1.4, 0); self.along(r, "barrel", 2); self.along(r, "pot", 3); mon = ("goblin", 2)
        elif t == "den":
            self.inside(r, "campfire", 1, 2.8); self.along(r, "bedroll", 2, .5, deep=1.05); self.inside(r, "bones", 4, 1); mon = ("goblin", 2) if self.L.theme == "goblin_den" else ("wolf", 3)
        elif t == "cavern":
            self.inside(r, "dripstone", 6, .9); self.inside(r, "mushrooms", 4, .7); self.inside(r, "bones", 2, 1); mon = ("wolf", 2)
        elif t == "pool":
            for i in range(r["x"] + 2, r["x"] + r["w"] - 2):
                for j in range(r["y"] + 2, r["y"] + r["d"] - 2):
                    u, v = (i + .5 - cx) / (r["w"] / 2 - 1.8), (j + .5 - cy) / (r["d"] / 2 - 1.8)
                    if not rough or u * u + v * v < 1.05:
                        self.pools.add((i, j))
            self.along(r, "pipe", 2, deep=.02) if self.L.theme == "sewer" else self.along(r, "mushrooms", 3); self.along(r, "barrel" if not rough else "rubble", 1); mark = None
        if t not in ("cavern",):
            self.torches(r, 6.5 if t == "boss" else 4.5)
        else:
            self.torches(r, 8)
        bad = self.busy | self.pools; free = [(x + .5, y + .5) for (x, y), o in self.L.cell.items() if o == r["name"] and not any((x + i, y + j) in bad or (x + i, y + j) not in self.L.cell for i in (-1, 0, 1) for j in (-1, 0, 1))] or [(x + .5, y + .5) for (x, y), o in self.L.cell.items() if o == r["name"] and (x, y) not in bad]; m = mark or (cx, cy); p = min(free, key=lambda q: math.dist(q, m)); self.marks[r["name"]] = (*p, 0)
        if mon:
            self.monsters.append(dict(room=r["name"], preset=mon[0], count=mon[1]))

    def moved(self, m, G, fn):
        k = Mesh(); fn(k)
        for (P, U, mat), g in zip(k.f, k.tag):
            m.f.append(([G.p(p) for p in P], U, mat)); m.tag.append(g)

    def jail(self, r):
        """Cells along the wall that has no door."""
        side = next((s for s in ((0, 1), (0, -1), (1, 0), (-1, 0)) if not any(d["out"] == s for d in r["doors"])), None)
        if side is None:
            return self.along(r, "chains", 4, deep=.05)
        L = r["w"] if side[1] else r["d"]; n = max(1, int(L // 3)); w = L / n; D = 2.4; a = {(0, 1): 0, (0, -1): 180, (1, 0): -90, (-1, 0): 90}[side]; mid = (r["x"] + r["w"] / 2 + side[0] * (r["w"] / 2 - D), r["y"] + r["d"] / 2 + side[1] * (r["d"] / 2 - D)); G = O.at((*mid, 0)).turn(a)
        for d in r["doors"]:                                      # a door in the side wall must stay free
            if (d["at"][0] - mid[0]) * side[0] + (d["at"][1] - mid[1]) * side[1] > -d["wide"] / 2 - .4:
                return self.along(r, "chains", 4, deep=.05)

        def go(m):
            def one(k):
                for i in range(n):
                    x0 = -L / 2 + i * w; x1 = x0 + w; q = Mesh(); bars(q, x0 + .05, x0 + w * .5 - .5, 2.4); bars(q, x0 + w * .5 + .5, x1 - .05, 2.4); q.box(O, (x0 + .05, -.05, 2.36), (x1 - .05, .05, 2.46), "iron", "x"); k.f += q.f; k.tag += q.tag; E = O.at((x0 + w * .5 - .5, 0, 0)).turn(70); g = Mesh(); bars(g, 0, .95, 2.3); [k.f.append(([E.p(p) for p in P], U, mt)) or k.tag.append(0) for P, U, mt in g.f]
                    if i:
                        k.box(O, (x0 - .12, -.1, 0), (x0 + .12, D, 2.6), self.t["wall"])
            self.moved(m, G, one)
        self.fixed.append((r["name"] + "_cells", go))
        for i in range(n):
            p = G.p((-L / 2 + (i + .5) * w, D - .1 - (.12 if self.t["rough"] else 0), 0)); self.put("chains", p[0], p[1], a); p = G.p((-L / 2 + (i + .5) * w + .5, D * .6, 0)); self.put("bones", p[0], p[1], self.rng.uniform(0, 360)); self.busy |= {(math.floor(G.p((-L / 2 + i * w + u, v, 0))[0]), math.floor(G.p((-L / 2 + i * w + u, v, 0))[1])) for u in [x * .5 + .2 for x in range(int(w * 2))] for v in (.3, 1.2, 2.1)}

    def corridors(self):
        """Torches in the corridors, not opposite each other and not too close."""
        C = self.L.cell; k = .06 if not self.t["rough"] else .20; T = [p["at"] for p in self.place if p["kind"] in ("torch", "brazier", "campfire")]; E = []
        for (x, y), o in sorted(C.items()):
            if o == "c":
                for dx, dy, a in ((0, 1, 0), (0, -1, 180), (1, 0, -90), (-1, 0, 90)):
                    if (x + dx, y + dy) not in C and all((x + dx * 0 + i * abs(dy), y + i * abs(dx)) in C and (x + dx + i * abs(dy), y + dy + i * abs(dx)) not in C for i in (-1, 1)):
                        E.append((x + .5 + dx * (.5 - k), y + .5 + dy * (.5 - k), a))
        self.rng.shuffle(E)
        for x, y, a in E:
            if all(math.dist((x, y), t[:2]) > 6.5 for t in T):
                self.put("torch", x, y, a); T.append((x, y))
                if self.rng.random() < .35:
                    b = math.radians(a); self.put("bones", x + math.sin(b) * .5, y - math.cos(b) * .5, self.rng.uniform(0, 360))
