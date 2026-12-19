"""
GNR 607 - Zero-crossing edge detector with coarse-to-fine tracking: desktop GUI.

Start it with:   python edge_gui.py        (or double-click run_gui.bat on Windows)

1. Open an image.
2. Pick the mode and edit the parameters (sigma, schedule, thresholds, ...).
3. Press Run. Click any entry in the "Results" list to view it.
4. Press Save results to write every map (PNG) + a parameter / edge-density summary to a folder.

Uses the same functions as the notebook and edge_detector.py (they must be in the same folder).
Requires: numpy, opencv-python, matplotlib, pillow  (tkinter ships with the standard Python installer).
"""
import csv
import queue
import threading
import traceback
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import numpy as np
import cv2
from PIL import Image, ImageTk

import edge_detector as ed

DEFAULTS = dict(sigma="2.0", start="5.0", end="1.0", step="1.0", custom="",
                t_high="0.10", t_low="0.05", min_len="10", radius="1")
SCRIPT_DIR = Path(__file__).resolve().parent


def fmt(s):
    return f"{s:g}"


def render(mask, bg="white"):
    """Edge mask -> RGB image (black edges on white, or white on black)."""
    out = np.full(mask.shape + (3,), 255 if bg == "white" else 0, np.uint8)
    out[mask] = 0 if bg == "white" else 255
    return out


def overlay(rgb, mask):
    out = rgb.copy()
    out[cv2.dilate(mask.astype(np.uint8), np.ones((2, 2), np.uint8)) > 0] = (255, 0, 0)
    return out


def parse_params(v):
    """Validate the entry strings; returns a dict or raises ValueError with a readable message."""
    def num(name, key, lo=None, hi=None, integer=False):
        try:
            x = int(v[key]) if integer else float(v[key])
        except ValueError:
            raise ValueError(f"{name} must be a {'whole number' if integer else 'number'}.")
        if lo is not None and x < lo:
            raise ValueError(f"{name} must be >= {lo}.")
        if hi is not None and x > hi:
            raise ValueError(f"{name} must be <= {hi}.")
        return x

    p = {}
    p["sigma"] = num("User sigma", "sigma", 0.3, 50)
    p["t_high"] = num("T_high", "t_high", 0, 5)
    p["t_low"] = num("T_low", "t_low", 0, 5)
    if p["t_low"] > p["t_high"]:
        raise ValueError("T_low must not exceed T_high.")
    p["min_len"] = num("Minimum length", "min_len", 1, 10000, integer=True)
    p["radius"] = num("Tracking radius", "radius", 1, 10, integer=True)

    custom = v["custom"].strip()
    if custom:
        try:
            sig = [float(t) for t in custom.replace(";", ",").replace(" ", ",").split(",") if t.strip()]
        except ValueError:
            raise ValueError("Custom sigma list must be numbers separated by commas, e.g. 5, 3.5, 2, 1")
        if len(sig) < 1 or min(sig) < 0.3:
            raise ValueError("Custom sigma list needs values >= 0.3.")
        if any(a <= b for a, b in zip(sig, sig[1:])):
            raise ValueError("Custom sigma list must be strictly decreasing (coarse -> fine).")
    else:
        s0, s1, st = num("Start sigma", "start", 0.3, 50), num("End sigma", "end", 0.3, 50), num("Step", "step", 0.01, 50)
        if s0 < s1:
            raise ValueError("Start sigma must be >= end sigma (we go from coarse to fine).")
        n = int(np.floor((s0 - s1) / st + 1e-9)) + 1
        if n > 60:
            raise ValueError("That schedule has more than 60 scales; increase the step.")
        sig = [round(s0 - i * st, 6) for i in range(n)]
    p["sigmas"] = sig
    return p


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("GNR 607 - Zero-crossing edge detector with coarse-to-fine tracking")
        self.geometry("1280x800")
        self.minsize(1000, 640)

        self.rgb = self.gray = self.bgr = None
        self.image_path = None
        self.views = {}          # name -> RGB array (display order preserved)
        self.results = None      # dict for saving
        self.photo = None
        self.vars = {k: tk.StringVar(value=val) for k, val in DEFAULTS.items()}
        self.mode = tk.StringVar(value="both")
        self.carry = tk.BooleanVar(value=False)
        self.stretch = tk.BooleanVar(value=False)
        self.vars["maxside"] = tk.StringVar(value="0")
        self.bg = tk.StringVar(value="white")
        self.status = tk.StringVar(value="Open an image to begin.")
        self.q = queue.Queue()
        self._build()

    # ------------------------------------------------------------------ layout
    def _build(self):
        left = ttk.Frame(self, padding=10)
        left.pack(side="left", fill="y")
        right = ttk.Frame(self, padding=(0, 10, 10, 10))
        right.pack(side="left", fill="both", expand=True)

        ttk.Button(left, text="Open image...", command=self.open_image).pack(fill="x")
        self.path_lbl = ttk.Label(left, text="(no image)", wraplength=270, foreground="#555")
        self.path_lbl.pack(fill="x", pady=(2, 8))

        mode = ttk.LabelFrame(left, text="What to compute", padding=6)
        mode.pack(fill="x")
        for text, val in [("Single sigma (user-specified)", "single"),
                          ("Coarse-to-fine tracking", "track"),
                          ("Both (recommended)", "both")]:
            ttk.Radiobutton(mode, text=text, variable=self.mode, value=val).pack(anchor="w")

        one = ttk.LabelFrame(left, text="Single-sigma detector", padding=6)
        one.pack(fill="x", pady=6)
        self._row(one, "Sigma", "sigma")

        sch = ttk.LabelFrame(left, text="Coarse-to-fine schedule", padding=6)
        sch.pack(fill="x")
        self._row(sch, "Start sigma (coarse)", "start")
        self._row(sch, "End sigma (fine)", "end")
        self._row(sch, "Step", "step")
        self._row(sch, "or custom list", "custom", width=14)
        ttk.Label(sch, text="custom list, e.g. 5, 3.5, 2, 1 (overrides above)",
                  foreground="#777").pack(anchor="w")

        th = ttk.LabelFrame(left, text="Thresholds and tracking", padding=6)
        th.pack(fill="x", pady=6)
        self._row(th, "T_high (start edge)", "t_high")
        self._row(th, "T_low (continue edge)", "t_low")
        self._row(th, "Min edge length (px)", "min_len")
        self._row(th, "Tracking radius (px)", "radius")
        ttk.Checkbutton(th, text="Carry-forward lost coarse edges",
                        variable=self.carry).pack(anchor="w", pady=(4, 0))

        pre = ttk.LabelFrame(left, text="Pre-processing (satellite images)", padding=6)
        pre.pack(fill="x")
        ttk.Checkbutton(pre, text="Contrast stretch (hazy images)", variable=self.stretch).pack(anchor="w")
        self._row(pre, "Max image side, px (0 = full)", "maxside", width=6)

        btns = ttk.Frame(left)
        btns.pack(fill="x", pady=(4, 0))
        self.run_btn = ttk.Button(btns, text="Run", command=self.run)
        self.run_btn.pack(side="left", fill="x", expand=True)
        ttk.Button(btns, text="Reset", command=self.reset).pack(side="left", padx=(6, 0))
        self.save_btn = ttk.Button(left, text="Save results...", command=self.save, state="disabled")
        self.save_btn.pack(fill="x", pady=(6, 0))
        self.progress = ttk.Progressbar(left, mode="indeterminate")
        self.progress.pack(fill="x", pady=(8, 0))
        ttk.Label(left, text="GNR 607 | Aditya, Pranav, Mahima, Sahithi", foreground="#666").pack(anchor="w", pady=(6, 0))

        # right side: list of results + image canvas
        top = ttk.Frame(right)
        top.pack(fill="both", expand=True)
        lst_frame = ttk.LabelFrame(top, text="Results", padding=4)
        lst_frame.pack(side="left", fill="y")
        self.listbox = tk.Listbox(lst_frame, width=26, exportselection=False, font=("Segoe UI", 10))
        self.listbox.pack(fill="y", expand=True)
        self.listbox.bind("<<ListboxSelect>>", lambda e: self.show_selected())
        bgf = ttk.Frame(lst_frame)
        bgf.pack(fill="x", pady=(6, 0))
        ttk.Label(bgf, text="Edges:").pack(side="left")
        for t, v in [("black on white", "white"), ("white on black", "black")]:
            ttk.Radiobutton(bgf, text=t, variable=self.bg, value=v,
                            command=self.redraw_all).pack(anchor="w")

        self.canvas = tk.Canvas(top, bg="#f2f2f2", highlightthickness=1, highlightbackground="#ccc")
        self.canvas.pack(side="left", fill="both", expand=True, padx=(8, 0))
        self.canvas.bind("<Configure>", lambda e: self.show_selected())
        ttk.Label(right, textvariable=self.status, anchor="w", relief="sunken",
                  padding=3).pack(fill="x", pady=(8, 0))

    def _row(self, parent, label, key, width=8):
        f = ttk.Frame(parent)
        f.pack(fill="x", pady=1)
        ttk.Label(f, text=label).pack(side="left")
        ttk.Entry(f, textvariable=self.vars[key], width=width, justify="right").pack(side="right")

    # ------------------------------------------------------------------ actions
    def reset(self):
        for k, val in DEFAULTS.items():
            self.vars[k].set(val)
        self.carry.set(False)
        self.stretch.set(False)
        self.vars["maxside"].set("0")
        self.mode.set("both")

    def open_image(self):
        path = filedialog.askopenfilename(
            title="Choose an image", initialdir=str(SCRIPT_DIR),
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.tif *.tiff"), ("All files", "*.*")])
        if not path:
            return
        try:
            self.bgr = self._load(path)
            rgb, gray = self._prepare(self.bgr)
        except Exception as e:
            messagebox.showerror("Cannot open image", str(e))
            return
        self.rgb, self.gray, self.image_path = rgb, gray, Path(path)
        self.path_lbl.config(text=f"{self.image_path.name}  ({self.bgr.shape[1]} x {self.bgr.shape[0]})")
        self.results = None
        self.save_btn.config(state="disabled")
        self.views = {"Original image": rgb}
        self.refresh_list()
        self.status.set("Image loaded. Set the parameters and press Run.")

    @staticmethod
    def _load(path):
        """Read PNG/JPG/TIFF incl. 16-bit and multi-band (uses the first three bands as colour; 1 band = grey)."""
        data = np.fromfile(path, dtype=np.uint8)
        im = cv2.imdecode(data, cv2.IMREAD_UNCHANGED)
        if im is None:
            raise ValueError("OpenCV could not decode this file.")
        if im.dtype != np.uint8:                           # 16-bit / float -> 8-bit
            im = im.astype(np.float64)
            lo, hi = np.percentile(im, 0.5), np.percentile(im, 99.5)
            im = np.clip((im - lo) / max(hi - lo, 1e-9), 0, 1) * 255
            im = im.astype(np.uint8)
        if im.ndim == 2:
            im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
        elif im.shape[2] == 1:
            im = cv2.cvtColor(im[..., 0], cv2.COLOR_GRAY2BGR)
        elif im.shape[2] >= 3:
            im = im[..., :3]                                # drop alpha / NIR / extra bands
        return im

    def _prepare(self, bgr):
        """Apply the optional pre-processing from the panel and return (rgb, gray in 0..1)."""
        try:
            ms = int(float(self.vars["maxside"].get()))
        except ValueError:
            raise ValueError("Max image side must be a whole number (0 = full size).")
        if ms > 0 and max(bgr.shape[:2]) > ms:
            f = ms / max(bgr.shape[:2])
            bgr = cv2.resize(bgr, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float64) / 255.0
        if self.stretch.get():
            lo, hi = np.percentile(gray, 2), np.percentile(gray, 98)
            gray = np.clip((gray - lo) / max(hi - lo, 1e-6), 0, 1)
            bgr = np.clip((bgr.astype(np.float64) / 255.0 - lo) / max(hi - lo, 1e-6), 0, 1)
            bgr = (bgr * 255).astype(np.uint8)
        return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), gray

    def run(self):
        if self.bgr is None:
            messagebox.showinfo("No image", "Please open an image first.")
            return
        try:
            p = parse_params({k: v.get() for k, v in self.vars.items()})
        except ValueError as e:
            messagebox.showerror("Invalid parameter", str(e))
            return
        try:
            self.rgb, self.gray = self._prepare(self.bgr)
        except ValueError as e:
            messagebox.showerror("Invalid parameter", str(e))
            return
        p["carry"] = self.carry.get()
        p["mode"] = self.mode.get()
        p["stretch"] = self.stretch.get()
        p["maxside"] = self.vars["maxside"].get()
        self.run_btn.config(state="disabled")
        self.save_btn.config(state="disabled")
        self.progress.start(12)
        self.status.set("Running...")
        threading.Thread(target=self._worker, args=(p,), daemon=True).start()
        self.after(100, self._poll)

    def _poll(self):
        try:
            res, err = self.q.get_nowait()
        except queue.Empty:
            self.after(100, self._poll)
            return
        self._done(res, err)

    def _worker(self, p):
        try:
            gray = self.gray
            res = {"params": p, "single": None, "raw": {}, "tracked": {}}
            if p["mode"] in ("single", "both"):
                res["single"] = ed.zero_crossing_edges(gray, p["sigma"], p["t_high"], p["t_low"], p["min_len"])[0]
            if p["mode"] in ("track", "both"):
                for s in p["sigmas"]:
                    res["raw"][s] = ed.zero_crossing_edges(gray, s, p["t_high"], p["t_low"], p["min_len"])[0]
                res["tracked"] = ed.coarse_to_fine(gray, p["sigmas"], p["t_high"], p["t_low"],
                                                   p["radius"], p["min_len"], p["carry"])
            self.q.put((res, None))
        except Exception:
            self.q.put((None, traceback.format_exc()))

    def _done(self, res, err):
        self.progress.stop()
        self.run_btn.config(state="normal")
        if err:
            messagebox.showerror("Error while running", err)
            self.status.set("Failed.")
            return
        self.results = res
        self.redraw_all()
        self.save_btn.config(state="normal")
        p = res["params"]
        msg = []
        if res["single"] is not None:
            msg.append(f"single sigma {fmt(p['sigma'])}: {ed.edge_density(res['single']):.2f}% edge pixels")
        if res["tracked"]:
            s_first, s_last = p["sigmas"][0], p["sigmas"][-1]
            msg.append(f"raw sigma {fmt(s_last)}: {ed.edge_density(res['raw'][s_last]):.2f}%  ->  "
                       f"tracked {fmt(s_first)}->{fmt(s_last)}: {ed.edge_density(res['tracked'][s_last]):.2f}%")
        self.status.set("Done.  " + "   |   ".join(msg))

    # ------------------------------------------------------------------ display
    def build_views(self):
        r, bg = self.results, self.bg.get()
        v = {"Original image": self.rgb}
        if r is None:
            return v
        p = r["params"]
        if r["single"] is not None:
            v[f"User sigma = {fmt(p['sigma'])}"] = render(r["single"], bg)
        if r["tracked"]:
            last = p["sigmas"][-1]
            v[f"FINAL tracked ({fmt(p['sigmas'][0])} -> {fmt(last)})"] = render(r["tracked"][last], bg)
            v["Overlay on image"] = overlay(self.rgb, r["tracked"][last])
            v["Raw vs tracked (side by side)"] = np.hstack(
                [render(r["raw"][last], bg), np.full((self.rgb.shape[0], 6, 3), 128, np.uint8),
                 render(r["tracked"][last], bg)])
            for s in p["sigmas"]:
                v[f"Tracked, sigma = {fmt(s)}"] = render(r["tracked"][s], bg)
            for s in p["sigmas"]:
                v[f"Raw, sigma = {fmt(s)}"] = render(r["raw"][s], bg)
        return v

    def redraw_all(self):
        sel = self.listbox.curselection()
        name = self.listbox.get(sel[0]) if sel else None
        self.views = self.build_views()
        self.refresh_list(name)

    def refresh_list(self, keep=None):
        self.listbox.delete(0, "end")
        for n in self.views:
            self.listbox.insert("end", n)
        names = list(self.views)
        idx = names.index(keep) if keep in names else (1 if len(names) > 1 and keep is None else 0)
        self.listbox.selection_set(idx)
        self.show_selected()

    def show_selected(self):
        sel = self.listbox.curselection()
        if not sel or not self.views:
            self.canvas.delete("all")
            return
        arr = self.views.get(self.listbox.get(sel[0]))
        if arr is None:
            return
        cw, ch = max(self.canvas.winfo_width(), 50), max(self.canvas.winfo_height(), 50)
        h, w = arr.shape[:2]
        scale = min(cw / w, ch / h)
        nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
        interp = cv2.INTER_AREA if scale < 1 else cv2.INTER_NEAREST
        self.photo = ImageTk.PhotoImage(Image.fromarray(cv2.resize(arr, (nw, nh), interpolation=interp)))
        self.canvas.delete("all")
        self.canvas.create_image(cw // 2, ch // 2, image=self.photo)

    # ------------------------------------------------------------------ saving
    def save(self):
        if self.results is None:
            return
        base = filedialog.askdirectory(title="Choose a folder to save the results into",
                                       initialdir=str(SCRIPT_DIR))
        if not base:
            return
        r, p = self.results, self.results["params"]
        out = Path(base) / f"{self.image_path.stem}_edges_{datetime.now():%Y%m%d_%H%M%S}"
        try:
            out.mkdir(parents=True, exist_ok=True)

            def w(name, arr):
                ok, buf = cv2.imencode(".png", cv2.cvtColor(arr, cv2.COLOR_RGB2BGR))
                if ok:
                    buf.tofile(str(out / name))

            for name, arr in self.build_views().items():
                if name == "Original image":
                    continue
                safe = (name.replace("->", "to").replace("=", "").replace("(", "").replace(")", "")
                        .replace(",", "").replace(" ", "_").replace("__", "_").lower())
                w(safe + ".png", arr)
            rows = []
            if r["single"] is not None:
                rows.append(("user_sigma", p["sigma"], ed.edge_density(r["single"])))
            for s in r["raw"]:
                rows.append(("raw", s, ed.edge_density(r["raw"][s])))
            for s in r["tracked"]:
                rows.append(("tracked", s, ed.edge_density(r["tracked"][s])))
            with open(out / "edge_density.csv", "w", newline="", encoding="utf-8") as f:
                cw = csv.writer(f)
                cw.writerow(["map", "sigma", "edge_density_percent"])
                cw.writerows([(a, b, round(c, 4)) for a, b, c in rows])
            with open(out / "parameters.txt", "w", encoding="utf-8") as f:
                f.write(f"image: {self.image_path}\n")
                for k in ("mode", "sigma", "sigmas", "t_high", "t_low", "min_len", "radius", "carry", "stretch", "maxside"):
                    f.write(f"{k}: {p[k]}\n")
        except Exception as e:
            messagebox.showerror("Could not save", str(e))
            return
        self.status.set(f"Saved to {out}")
        messagebox.showinfo("Saved", f"Results saved to:\n{out}")


if __name__ == "__main__":
    App().mainloop()
