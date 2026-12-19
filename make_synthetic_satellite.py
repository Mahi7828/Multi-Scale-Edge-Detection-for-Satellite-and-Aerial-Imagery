"""
Generates SIMULATED satellite-style test images (not real satellite data) for testing the edge detector.

    python make_synthetic_satellite.py [output_folder]

Scenes (each targets one test case):
  sat_01_urban_grid        sharp man-made edges: roads, building footprints, shadows
  sat_02_airport           long straight runways / taxiways / apron
  sat_03_port              coastal port: piers, container blocks, ships, sea
  sat_04_river_fields      natural boundaries: winding river, crop fields, forest edge
  sat_05_coastline         soft low-contrast coast with shallow-water gradient
  sat_06_multiband_4band   4-band 16-bit TIFF (B, G, R, NIR) -> tests the data pipeline
  sat_07_panchromatic      single-channel grayscale version of the urban scene
  sat_08_hazy_noisy        urban scene with haze, low contrast and sensor noise
  sat_09_large_3600px      large image (3600 x 3600) to test speed / memory
"""
import sys
from pathlib import Path
import numpy as np
import cv2

H, W = 1000, 1400


# ---------------------------------------------------------------- helpers
def fbm(h, w, rng, octaves=5, base=6, persistence=0.55):
    """Smooth multi-scale noise in [0, 1]."""
    out = np.zeros((h, w), np.float32)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        n = base * 2 ** o
        g = rng.random((max(2, int(n * h / w)) + 1, n + 1)).astype(np.float32)
        out += amp * cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)
        total += amp
        amp *= persistence
    out /= total
    return np.clip((out - out.min()) / (out.max() - out.min() + 1e-9), 0, 1)


def col(r, g, b):
    return np.array([b, g, r], np.float32) / 255.0   # BGR order (OpenCV)


def fill(img, mask, color, texture=None, strength=0.12):
    c = np.asarray(color, np.float32)
    layer = np.ones_like(img) * c
    if texture is not None:
        layer = layer * (1 + strength * (texture[..., None] - 0.5) * 2)
    m = mask.astype(np.float32)[..., None]
    return img * (1 - m) + layer * m


def poly_mask(h, w, pts):
    m = np.zeros((h, w), np.uint8)
    cv2.fillPoly(m, [np.round(np.array(pts)).astype(np.int32)], 1)
    return m > 0


def finish(img, rng, grain=0.012, blur=0.8):
    img = cv2.GaussianBlur(img, (0, 0), blur)            # sensor point-spread
    img = img + rng.normal(0, grain, img.shape).astype(np.float32)
    return np.clip(img, 0, 1)


def to_u8(img):
    return np.clip(img * 255 + 0.5, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- scenes
def urban(h=H, w=W, seed=1):
    rng = np.random.default_rng(seed)
    tex = fbm(h, w, rng, 6, 8)
    img = np.ones((h, w, 3), np.float32) * col(120, 125, 105)
    img = fill(img, np.ones((h, w), bool), col(130, 128, 112), tex, 0.25)
    xs = np.cumsum(rng.integers(110, 190, 20)); xs = xs[xs < w - 60]
    ys = np.cumsum(rng.integers(100, 170, 20)); ys = ys[ys < h - 60]
    xs = np.r_[0, xs, w]; ys = np.r_[0, ys, h]
    road = np.zeros((h, w), np.uint8)
    rw = 16
    for x in xs[1:-1]:
        cv2.rectangle(road, (x - rw // 2, 0), (x + rw // 2, h), 1, -1)
    for y in ys[1:-1]:
        cv2.rectangle(road, (0, y - rw // 2), (w, y + rw // 2), 1, -1)
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            x0, x1, y0, y1 = xs[i] + rw, xs[i + 1] - rw, ys[j] + rw, ys[j + 1] - rw
            if x1 - x0 < 25 or y1 - y0 < 25:
                continue
            if rng.random() < 0.15:                       # park
                m = np.zeros((h, w), np.uint8); cv2.rectangle(m, (x0, y0), (x1, y1), 1, -1)
                img = fill(img, m > 0, col(70, 120, 60), tex, 0.3)
                continue
            n = rng.integers(2, 6)
            for _ in range(n):                            # buildings with shadows
                bw, bh = rng.integers(20, max(21, (x1 - x0) // 2)), rng.integers(20, max(21, (y1 - y0) // 2))
                bx, by = rng.integers(x0, max(x0 + 1, x1 - bw)), rng.integers(y0, max(y0 + 1, y1 - bh))
                sh = np.zeros((h, w), np.uint8)
                cv2.rectangle(sh, (bx + 6, by + 6), (bx + bw + 6, by + bh + 6), 1, -1)
                img = fill(img, sh > 0, col(45, 45, 50))
                b = np.zeros((h, w), np.uint8); cv2.rectangle(b, (bx, by), (bx + bw, by + bh), 1, -1)
                v = rng.integers(150, 235)
                img = fill(img, b > 0, col(v, v - 5, v - 12), tex, 0.06)
    img = fill(img, road > 0, col(70, 70, 74), tex, 0.08)
    for x in xs[1:-1]:                                    # dashed centre lines
        for y in range(0, h, 30):
            cv2.line(img, (int(x), y), (int(x), y + 14), (0.85, 0.85, 0.8), 1)
    return finish(img, rng)


def airport(h=H, w=W, seed=2):
    rng = np.random.default_rng(seed)
    tex = fbm(h, w, rng, 6, 6)
    img = fill(np.ones((h, w, 3), np.float32), np.ones((h, w), bool), col(150, 145, 110), tex, 0.3)
    def strip(c, ang, length, width, color, marks=False):
        nonlocal img
        a = np.deg2rad(ang); d = np.array([np.cos(a), np.sin(a)]); n = np.array([-d[1], d[0]])
        p = np.array(c, float)
        pts = [p - d * length / 2 - n * width / 2, p + d * length / 2 - n * width / 2,
               p + d * length / 2 + n * width / 2, p - d * length / 2 + n * width / 2]
        img = fill(img, poly_mask(h, w, pts), color, tex, 0.04)
        if marks:
            for t in np.arange(-length / 2 + 40, length / 2 - 40, 55):
                q0, q1 = p + d * t, p + d * (t + 25)
                cv2.line(img, tuple(np.int32(q0)), tuple(np.int32(q1)), (0.92, 0.92, 0.92), 3)
    strip((700, 420), 18, 1250, 46, col(60, 60, 64), True)
    strip((600, 700), 18, 1100, 40, col(64, 64, 68), True)
    strip((650, 560), 18, 1000, 12, col(85, 85, 88))
    for x in (250, 480, 710, 940):
        strip((x, 560 + 0.32 * (x - 650)), 108, 150, 12, col(85, 85, 88))
    apron = np.array([[900, 520], [1280, 640], [1230, 800], [850, 690]])
    img = fill(img, poly_mask(h, w, apron), col(130, 130, 128), tex, 0.05)
    for k in range(7):                                    # aircraft
        c = apron.mean(0) + rng.normal(0, 50, 2) * np.array([1.2, 0.8])
        cv2.line(img, tuple(np.int32(c - [14, 6])), tuple(np.int32(c + [14, 6])), (0.95, 0.95, 0.95), 4)
        cv2.line(img, tuple(np.int32(c - [3, 14])), tuple(np.int32(c + [3, 14])), (0.95, 0.95, 0.95), 3)
    for pts in ([[820, 480], [900, 500], [890, 540], [810, 520]], [[760, 560], [830, 585], [820, 610], [750, 585]]):
        img = fill(img, poly_mask(h, w, pts), col(205, 200, 195), None)
    return finish(img, rng)


def port(h=H, w=W, seed=3):
    rng = np.random.default_rng(seed)
    tex = fbm(h, w, rng, 6, 10)
    sea = np.ones((h, w, 3), np.float32) * col(20, 70, 105)
    sea = sea * (1 + 0.25 * (tex[..., None] - 0.5))
    coast_y = (330 + 40 * np.sin(np.linspace(0, 5, w))).astype(int)
    land = np.arange(h)[:, None] > coast_y[None, :]
    img = fill(sea, land, col(140, 135, 120), tex, 0.25)
    for x in range(120, w - 100, 190):                    # piers
        pw = 56
        m = np.zeros((h, w), np.uint8); cv2.rectangle(m, (x, int(coast_y[x]) - 170), (x + pw, int(coast_y[x]) + 10), 1, -1)
        img = fill(img, m > 0, col(150, 150, 148), tex, 0.05)
        if rng.random() < 0.8:                            # ship alongside
            sx = x + pw + 4
            ship = [[sx, coast_y[x] - 160], [sx + 26, coast_y[x] - 160], [sx + 32, coast_y[x] - 130],
                    [sx + 26, coast_y[x] - 20], [sx, coast_y[x] - 20]]
            img = fill(img, poly_mask(h, w, ship), col(*[(40, 45, 55), (150, 50, 45), (200, 200, 195)][rng.integers(0, 3)]))
    ym = int(coast_y.max()) + 30
    for y in range(ym, h - 60, 70):                       # container yard
        for x in range(60, w - 60, 52):
            if rng.random() < 0.9:
                m = np.zeros((h, w), np.uint8); cv2.rectangle(m, (x, y), (x + 40, y + 22), 1, -1)
                c = col(*[(70, 90, 140), (150, 60, 50), (190, 170, 80), (60, 120, 90), (200, 200, 195), (120, 70, 40)][rng.integers(0, 6)])
                img = fill(img, m > 0, c)
    return finish(img, rng)


def river_fields(h=H, w=W, seed=4):
    rng = np.random.default_rng(seed)
    tex = fbm(h, w, rng, 6, 8)
    seeds = rng.random((70, 2)) * [w, h]
    gx, gy = np.meshgrid(np.arange(0, w, 4), np.arange(0, h, 4))
    d = (gx[..., None] - seeds[:, 0]) ** 2 + (gy[..., None] - seeds[:, 1]) ** 2
    lab = cv2.resize(d.argmin(-1).astype(np.float32), (w, h), interpolation=cv2.INTER_NEAREST).astype(int)
    palette = [col(110, 150, 60), col(170, 165, 90), col(95, 130, 55), col(150, 120, 75), col(120, 160, 80),
               col(185, 170, 110), col(80, 120, 50)]
    pick = rng.integers(0, len(palette), 70)
    img = np.zeros((h, w, 3), np.float32)
    for i in range(70):
        img = fill(img, lab == i, palette[pick[i]], tex * 0.7 + rng.random() * 0.3, 0.25)
    # forest (rough, dark) region at top-right
    fm = fbm(h, w, rng, 4, 3) > 0.52
    fm &= (np.arange(w)[None, :] > 0.55 * w) & (np.arange(h)[:, None] < 0.55 * h)
    rough = fbm(h, w, rng, 7, 40)
    img = fill(img, fm, col(35, 75, 40), rough, 0.5)
    # winding river with soft banks
    t = np.linspace(0, 1, 1500)
    cx = w * (0.15 + 0.7 * t) + 90 * np.sin(8 * t) + 40 * np.sin(23 * t)
    cy = h * (0.15 + 0.7 * (1 - t) ** 1.0) + 70 * np.cos(6 * t)
    river = np.zeros((h, w), np.float32)
    cv2.polylines(river, [np.int32(np.c_[cx, cy])], False, 1.0, 26)
    bank = cv2.GaussianBlur(river, (0, 0), 14)
    wet = cv2.GaussianBlur(river, (0, 0), 5)
    img = fill(img, bank > 0.12, col(165, 145, 100), tex, 0.1) * 1.0
    img = img * (1 - 0.0) + 0 * img
    water = np.clip(wet * 1.6, 0, 1)
    img = img * (1 - water[..., None]) + col(45, 90, 110) * water[..., None] * (1 + 0.1 * (tex[..., None] - 0.5))
    return finish(img, rng, 0.012, 1.0)


def coastline(h=H, w=W, seed=5):
    rng = np.random.default_rng(seed)
    tex = fbm(h, w, rng, 6, 6)
    x = np.arange(w)
    shore = 520 + 150 * np.sin(x / 210.0) + 60 * np.sin(x / 53.0) + 25 * np.sin(x / 17.0)
    yy = np.arange(h)[:, None]
    landm = (yy > shore[None, :]).astype(np.uint8)
    dl = cv2.distanceTransform(landm, cv2.DIST_L2, 5)          # distance to sea, inside land
    ds = cv2.distanceTransform(1 - landm, cv2.DIST_L2, 5)      # distance to land, inside sea
    dist = np.where(landm > 0, dl, -ds)                        # >0 land, <0 sea (true distance to shore)
    sea_depth = np.clip(-dist / 220.0, 0, 1)
    shallow = col(110, 175, 170); deep = col(15, 55, 95)
    sea = shallow * (1 - sea_depth[..., None]) + deep * sea_depth[..., None]
    sea = sea * (1 + 0.08 * (tex[..., None] - 0.5))
    land = col(160, 150, 105)
    veg = np.clip(dist / 260.0, 0, 1)[..., None]
    land_img = land * (1 - veg) + col(95, 125, 70) * veg
    land_img = land_img * (1 + 0.3 * (fbm(h, w, rng, 7, 12)[..., None] - 0.5))
    a = np.clip((dist + 6) / 12.0, 0, 1)[..., None]       # soft wet-sand transition
    img = sea * (1 - a) + land_img * a
    foam = np.exp(-(dist + 4) ** 2 / 20.0)[..., None] * 0.45
    img = img + foam
    return finish(img, rng, 0.01, 1.2)


def hazy(base):
    rng = np.random.default_rng(8)
    h, w = base.shape[:2]
    haze = (0.55 + 0.25 * fbm(h, w, rng, 3, 2))[..., None] * np.array([0.92, 0.88, 0.80], np.float32)
    img = 0.38 * base + 0.62 * haze
    img = img + rng.normal(0, 0.02, img.shape).astype(np.float32)
    return np.clip(img, 0, 1)


def big(n=3600, seed=9):
    rng = np.random.default_rng(seed)
    tiles = [urban(1200, 1200, seed + k) for k in range(6)] + [river_fields(1200, 1200, seed + 10 + k) for k in range(3)]
    order = rng.permutation(9)
    rows = [np.hstack([tiles[order[3 * r + c]] for c in range(3)]) for r in range(3)]
    return np.vstack(rows)


def save_all(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    jpg = [cv2.IMWRITE_JPEG_QUALITY, 93]
    scenes = {"sat_01_urban_grid": urban(), "sat_02_airport": airport(), "sat_03_port": port(),
              "sat_04_river_fields": river_fields(), "sat_05_coastline": coastline()}
    for name, im in scenes.items():
        cv2.imwrite(str(out / f"{name}.jpg"), to_u8(im), jpg)
    u = scenes["sat_01_urban_grid"]
    pan = cv2.cvtColor(to_u8(u), cv2.COLOR_BGR2GRAY)
    cv2.imwrite(str(out / "sat_07_panchromatic.png"), pan)
    cv2.imwrite(str(out / "sat_08_hazy_noisy.jpg"), to_u8(hazy(u)), jpg)
    # 4-band 16-bit TIFF: B, G, R, NIR  (NIR high for vegetation, low for water / roofs)
    rf = cv2.resize(scenes["sat_04_river_fields"], (800, 570), interpolation=cv2.INTER_AREA)
    b, g, r = rf[..., 0], rf[..., 1], rf[..., 2]
    veg = np.clip((g - 0.6 * (r + b)) * 5 + 0.35, 0, 1)
    rng = np.random.default_rng(6)
    nir = np.clip(0.08 + 0.75 * veg + rng.normal(0, 0.01, veg.shape), 0, 1).astype(np.float32)
    four = np.dstack([b, g, r, nir])
    cv2.imwrite(str(out / "sat_06_multiband_4band.tif"), (four * 65535).astype(np.uint16),
                [cv2.IMWRITE_TIFF_COMPRESSION, 5])
    cv2.imwrite(str(out / "sat_09_large_3600px.jpg"), to_u8(big()), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return sorted(p.name for p in out.iterdir())


if __name__ == "__main__":
    print(save_all(sys.argv[1] if len(sys.argv) > 1 else "satellite_samples"))
