"""
GNR 607 - Zero-crossing (LoG) edge detector with coarse-to-fine tracking.

Usage
    python edge_detector.py Image_1.jpeg                 # user sigma = 2.0 (default)
    python edge_detector.py Image_1.jpeg --sigma 2.5     # user-specified sigma
    python edge_detector.py Image_*.jpeg Image_4.png --sigma 1.5
    python edge_detector.py Image_8.jpeg --carry-forward     # keep blurred coarse edges

For each image, outputs go to outputs/<image name>/:
    user_sigma_<s>.png         edge map for the user-specified sigma
    raw_sigma_<s>.png          independent zero-crossings at sigma = 5, 4, 3, 2, 1
    tracked_sigma_<s>.png      coarse-to-fine tracked edges at each step
    final_tracked.png          final result (sigma 5 -> 1, step 1)
    overlay.png                final result drawn in red on the input
    comparison.png             labelled 2 x 4 grid (no cropping)
    edge_density_vs_sigma.png  raw vs tracked edge density
plus outputs/edge_density_summary.csv for all images processed.

Requires: numpy, opencv-python, matplotlib   (the notebook has the full write-up)
"""
import argparse
import csv
from pathlib import Path

import cv2
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({"axes.titlesize": 18, "axes.titleweight": "bold", "axes.labelsize": 14})

SIGMA_START, SIGMA_END, SIGMA_STEP = 5.0, 1.0, 1.0
SIGMAS = [float(s) for s in np.arange(SIGMA_START, SIGMA_END - 1e-9, -SIGMA_STEP)]
T_HIGH, T_LOW, MIN_LEN, TRACK_RADIUS = 0.10, 0.05, 10, 1
CARRY_FORWARD = False   # set by --carry-forward
OUT_DIR = Path("outputs")


def log_kernel(sigma):
    """Scale-normalised LoG kernel  sigma^2 * laplacian(G_sigma), built from its formula."""
    r = int(np.ceil(4 * sigma))
    y, x = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float64)
    r2 = x**2 + y**2
    k = (r2 - 2 * sigma**2) / (2 * np.pi * sigma**6) * np.exp(-r2 / (2 * sigma**2))
    k -= k.mean()                       # zero DC response -> flat regions give exactly 0
    return sigma**2 * k


def log_response(gray, sigma):
    """L_sigma = sigma^2 * LoG * I   (gray is float in [0, 1])."""
    return cv2.filter2D(gray, cv2.CV_64F, log_kernel(sigma), borderType=cv2.BORDER_REFLECT)


def zero_crossings(L):
    """Mark sign changes of L between neighbours; return (mask, jump |L(p) - L(q)|)."""
    H, W = L.shape
    zc = np.zeros((H, W), bool)
    jump = np.zeros((H, W))
    pairs = [  # (pixel p, neighbour q): right, down, down-right, down-left
        ((slice(None), slice(0, -1)),    (slice(None), slice(1, None))),
        ((slice(0, -1), slice(None)),    (slice(1, None), slice(None))),
        ((slice(0, -1), slice(0, -1)),   (slice(1, None), slice(1, None))),
        ((slice(0, -1), slice(1, None)), (slice(1, None), slice(0, -1))),
    ]
    for sp, sq in pairs:
        a, b = L[sp], L[sq]
        cross = (a * b) < 0
        d = np.where(cross, np.abs(a - b), 0.0)
        mark_a = cross & (np.abs(a) <= np.abs(b))    # mark the pixel closer to zero
        mark_b = cross & ~mark_a
        zc[sp] |= mark_a
        zc[sq] |= mark_b
        jump[sp] = np.maximum(jump[sp], np.where(mark_a, d, 0))
        jump[sq] = np.maximum(jump[sq], np.where(mark_b, d, 0))
    return zc, jump


def detect(gray, sigma):
    """Return (all zero-crossings, estimated edge contrast h_hat, LoG response)."""
    L = log_response(gray, sigma)
    zc, jump = zero_crossings(L)
    contrast = np.sqrt(2 * np.pi) * sigma * jump      # h_hat, Section 1.3
    return zc, contrast, L


def keep_components(mask, seeds, min_len=1):
    """Keep 8-connected components of `mask` that touch a seed pixel and have >= min_len pixels."""
    n, lab = cv2.connectedComponents(mask.astype(np.uint8), connectivity=8)
    good = np.zeros(n, bool)
    good[np.unique(lab[seeds & mask])] = True
    if min_len > 1:
        good &= np.bincount(lab.ravel(), minlength=n) >= min_len
    good[0] = False
    return good[lab]


def zero_crossing_edges(gray, sigma, t_high=T_HIGH, t_low=T_LOW, min_len=MIN_LEN):
    """Single-scale zero-crossing edge detector (used for the user-specified sigma)."""
    zc, contrast, L = detect(gray, sigma)
    edges = keep_components(zc & (contrast >= t_low), contrast >= t_high, min_len)
    return edges, L


def coarse_to_fine(gray, sigmas=SIGMAS, t_high=T_HIGH, t_low=T_LOW,
                   radius=TRACK_RADIUS, min_len=MIN_LEN, carry_forward=CARRY_FORWARD):
    """Edge focusing: detect at sigmas[0], then follow each edge down to sigmas[-1].
    carry_forward=True keeps coarse edge pixels that find no match at the next scale
    (they stay at their last position instead of being deleted).
    Returns {sigma: tracked edge map}; the last entry is the final result."""
    tracked, _ = zero_crossing_edges(gray, sigmas[0], t_high, t_low, min_len)
    out = {sigmas[0]: tracked}
    kernel = np.ones((2 * radius + 1, 2 * radius + 1), np.uint8)
    for s in sigmas[1:]:
        zc, contrast, _ = detect(gray, s)
        candidates = zc & (contrast >= t_low)
        search_band = cv2.dilate(tracked.astype(np.uint8), kernel) > 0
        matched = keep_components(candidates & search_band, candidates & search_band, min_len)
        if carry_forward:
            # coarse edge pixels with no fine-scale edge within `radius` -> keep them where they were
            lost = tracked & ~(cv2.dilate(matched.astype(np.uint8), kernel) > 0)
            matched = matched | lost
        tracked = matched
        out[s] = tracked
    return out


def edge_density(mask):
    """Percentage of image pixels marked as edge."""
    return 100.0 * mask.mean()


def load_gray(path):
    bgr = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if bgr is None:
        raise FileNotFoundError(path)
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float64) / 255.0
    return rgb, gray


def show_edges(ax, mask, title):
    """Black edges on white; the full image is always shown (no cropping)."""
    ax.imshow(~mask, cmap="gray", vmin=0, vmax=1)
    ax.set_title(title)
    ax.axis("off")


def save_mask(mask, path):
    cv2.imwrite(str(path), np.where(mask, 0, 255).astype(np.uint8))


def overlay(rgb, mask, color=(255, 0, 0)):
    out = rgb.copy()
    m = cv2.dilate(mask.astype(np.uint8), np.ones((2, 2), np.uint8)) > 0   # 2 px so it is visible
    out[m] = color
    return out


def grid_figsize(img_shape, ncols, nrows, tile_w=4.6, title_h=0.55):
    """Figure size that keeps every tile at the image's own aspect ratio -> nothing gets cut."""
    h, w = img_shape[:2]
    tile_h = tile_w * h / w
    return (tile_w * ncols, (tile_h + title_h) * nrows)


def process(path, user_sigma, rows):
    rgb, gray = load_gray(path)
    d = OUT_DIR / path.stem
    d.mkdir(parents=True, exist_ok=True)

    user, _ = zero_crossing_edges(gray, user_sigma)
    save_mask(user, d / f"user_sigma_{user_sigma:g}.png")
    print(f"{path.name}: user sigma = {user_sigma:g} -> {edge_density(user):.2f} % edge pixels")

    raw = {s: zero_crossing_edges(gray, s)[0] for s in SIGMAS}
    tracked = coarse_to_fine(gray, carry_forward=CARRY_FORWARD)
    for s in SIGMAS:
        save_mask(raw[s], d / f"raw_sigma_{s:g}.png")
        save_mask(tracked[s], d / f"tracked_sigma_{s:g}.png")
        rows.append({"image": path.name, "sigma": s,
                     "raw_density_pct": round(edge_density(raw[s]), 3),
                     "tracked_density_pct": round(edge_density(tracked[s]), 3)})
        print(f"   sigma {s:g}: raw {edge_density(raw[s]):6.2f} %   tracked {edge_density(tracked[s]):6.2f} %")
    final = tracked[SIGMAS[-1]]
    save_mask(final, d / "final_tracked.png")
    ov = overlay(rgb, final)
    cv2.imwrite(str(d / "overlay.png"), cv2.cvtColor(ov, cv2.COLOR_RGB2BGR))

    panels = [("Original", rgb, None)] + [(f"σ = {s:g}", None, raw[s]) for s in SIGMAS]
    panels += [("Tracked 5 → 1", None, final), ("Tracked (overlay)", ov, None)]
    fig, ax = plt.subplots(2, 4, figsize=grid_figsize(gray.shape, 4, 2), constrained_layout=True)
    for a, (title, im, mask) in zip(ax.ravel(), panels):
        if mask is None:
            a.imshow(im); a.set_title(title); a.axis("off")
        else:
            show_edges(a, mask, title)
    fig.suptitle(f"{path.name}", fontsize=20, fontweight="bold")
    fig.savefig(d / "comparison.png", dpi=200, facecolor="white")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 5), constrained_layout=True)
    ax.plot(SIGMAS, [edge_density(raw[s]) for s in SIGMAS], "o-", lw=2, label="raw")
    ax.plot(SIGMAS, [edge_density(tracked[s]) for s in SIGMAS], "s--", lw=2, label="tracked")
    ax.set_xticks(SIGMAS); ax.invert_xaxis(); ax.grid(alpha=0.3); ax.legend()
    ax.set_xlabel("σ"); ax.set_ylabel("Edge density (% of pixels)"); ax.set_title(f"Edge density vs σ — {path.name}")
    fig.savefig(d / "edge_density_vs_sigma.png", dpi=150, facecolor="white")
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description="Zero-crossing edge detector with coarse-to-fine tracking")
    p.add_argument("images", nargs="+", type=Path)
    p.add_argument("--sigma", type=float, default=2.0, help="user-specified sigma (default 2.0)")
    p.add_argument("--carry-forward", action="store_true",
                   help="keep coarse edges that find no match at a finer sigma (keeps blurred edges)")
    args = p.parse_args()
    global CARRY_FORWARD
    CARRY_FORWARD = args.carry_forward
    if args.sigma <= 0:
        p.error("sigma must be positive")
    rows = []
    for path in args.images:
        process(path, args.sigma, rows)
    with open(OUT_DIR / "edge_density_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    print(f"Saved results in {OUT_DIR.resolve()}")


if __name__ == "__main__":
    main()
