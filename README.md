# Multi-Scale Edge Detection for Satellite and Aerial Imagery

> A multi-scale edge detection toolkit built on Laplacian-of-Gaussian (LoG) zero-crossings and coarse-to-fine edge tracking. It finds edges at a large blur scale (sigma = 5) and tracks them down to a fine scale (sigma = 1). The result keeps the clean structure of the coarse scale and the accurate position of the fine scale. It comes with a desktop GUI, so no programming is needed to use it.

Course project for **GNR 607**, IIT Bombay.

![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![OpenCV](https://img.shields.io/badge/OpenCV-4.x-green)
![GUI](https://img.shields.io/badge/GUI-Tkinter-orange)

![Raw sigma=1 (left) vs coarse-to-fine tracked (right) on a coastal suburb](gui_results/A_coastal_suburb/raw_vs_tracked_side_by_side.png)

*Left: plain single-scale detector (sigma = 1). Right: coarse-to-fine tracked result (sigma 5 to 1). Much of the fine texture is gone, while the main structures stay.*

---

## The Idea (in simple words)

An edge is a place where brightness changes quickly. Before looking for edges, the image is blurred a little. The amount of blur is **sigma**.

| Sigma | Good | Bad |
|---|---|---|
| **Small (1)** | Edges are in exactly the right place | Picks up noise and texture, so the result is messy |
| **Large (5)** | Only the big, important edges survive | Edge positions are less precise |

**Coarse-to-fine tracking** uses both. Edges are found at sigma = 5, then followed through sigma = 4, 3, 2 and finally 1. Only edges that can be traced back to the coarse scale are kept.

---

## Features

- **LoG zero-crossing detector** (Marr-Hildreth) with a **scale-normalised** response (sigma squared times the LoG), so the same thresholds work at every sigma
- **Sigma-independent edge contrast estimate**, derived from the step-edge response
- **Hysteresis thresholding** (`T_high` to start an edge, `T_low` to continue it)
- **Coarse-to-fine edge tracking** (edge focusing, after Bergholm) with a configurable schedule
- **Carry-forward option** that keeps blurred edges which would otherwise fade at fine scales
- **Desktop GUI** with all parameters, live result viewer, overlay view and one-click saving
- **Command-line tool** for batch processing
- Handles satellite-style inputs: 16-bit and multi-band TIFF, contrast stretch for hazy images, automatic downscaling of very large images

---

## Results

### Real satellite and aerial images (`gui_results/`)

Default settings, run through the GUI. Edge density is the percentage of pixels marked as edge.

| Scene | Raw sigma = 1 | Tracked (5 to 1) | Reduction |
|---|---|---|---|
| Coastal suburb | 10.64% | 6.30% | 1.69x |
| Airfield and settlement | 56.00% | 27.11% | 2.07x |
| Snow-covered mountains | 14.46% | 7.76% | 1.86x |
| Dense city centre | 40.01% | 17.83% | 2.24x |

### From the project report

- On a synthetic image with known boundaries and moderate noise, the single-scale sigma = 1 detector collapses (precision 0.06, F-score 0.11), while tracking keeps **precision 0.94 and F-score 0.86**.
- On eight photographs, tracking cuts edge density by **1.7x to 3.1x** and rejects **24 to 47%** of the sigma = 1 edge pixels as texture or noise.
- Carry-forward keeps **94 to 100%** of the coarse edges, at the cost of less precise placement for the edges it keeps.

Full derivations and experiments are in [`report/GNR607_ZeroCrossing_Report.pdf`](report/GNR607_ZeroCrossing_Report.pdf).

---

## Getting Started

### Install

```bash
git clone https://github.com/Mahi7828/multiscale-edge-detection.git
cd multiscale-edge-detection
python -m pip install -r requirements.txt
```

Requires Python 3.9+. On Linux you may also need `sudo apt install python3-tk`.

### Run the GUI

```bash
python edge_gui.py
```

Or double-click `run_gui.bat` on Windows (`sh run_gui.sh` on Mac/Linux).

1. Click **Open image...** and choose a PNG, JPG or TIFF.
2. Keep the default settings (or change them).
3. Click **Run**.
4. Pick **FINAL tracked (5 to 1)** in the results list. Use **Raw vs tracked** to compare.
5. Click **Save results...** to export everything.

### Run from the command line

```bash
python edge_detector.py image.jpg --sigma 2.5
python edge_detector.py image1.jpg image2.jpg --sigma 1.5 --carry-forward
```

Outputs go to `outputs/<image name>/`, with a summary in `outputs/edge_density_summary.csv`.

### Build a single Windows program (optional)

```bash
build_exe.bat    # creates dist\EdgeDetector.exe
```

---

## Parameters

| Parameter | Default | Meaning |
|---|---|---|
| Start / End / Step sigma | 5 / 1 / 1 | The coarse-to-fine schedule (or give a custom list such as `5, 3.5, 2, 1`) |
| `T_high` | 0.10 | Minimum contrast for an edge to **begin**. Raise it to keep only strong edges |
| `T_low` | 0.05 | Weaker parts are accepted down to this contrast once an edge has begun |
| Min edge length | 10 px | Shorter edge pieces are removed |
| Tracking radius | 1 px | How far an edge may move between two sigma steps |
| Carry-forward | off | Keep coarse edges that fade at fine scales |
| Contrast stretch | off | Helps hazy or low-contrast images |
| Max image side | 0 (full) | Downscale large images for speed |

**Tips:** for cluttered results (forests, dense cities), raise `T_high` to 0.15 to 0.20 and the minimum length to 20 to 30. For too few edges, lower the thresholds or turn on carry-forward.

---

## Project Structure

```
.
|-- edge_detector.py            # core algorithm + command-line tool
|-- edge_gui.py                 # Tkinter desktop application
|-- make_synthetic_satellite.py # generates simulated satellite test scenes
|-- run_gui.bat / run_gui.sh    # launchers
|-- build_exe.bat               # builds a standalone Windows .exe
|-- requirements.txt
|-- report/                     # project report (PDF)
`-- gui_results/                # outputs on four real satellite/aerial images
```

---

## How It Works

1. Build a scale-normalised LoG kernel for each sigma and compute the response.
2. Mark **zero-crossings** (sign changes of the response). Their strength gives an edge contrast estimate that does not depend on sigma.
3. Apply **hysteresis thresholds** and remove short pieces.
4. At the coarsest sigma, keep the detected edges. At each finer sigma, keep only zero-crossings within the tracking radius of a previously tracked edge.
5. The final map is the result at the finest sigma.

---

## Limitations

- Tracking **cannot add edges** that are missing at sigma = 5 (fine detail, low-contrast boundaries).
- **Blurred edges fade** during tracking. The carry-forward option is a practical fix, but it places those edges less accurately.
- Zero-crossing detectors are **more noise-sensitive than Canny**. A gradient-based baseline would be a natural extension.
- Edge density describes the output but is **not an accuracy measure**. A full evaluation would need human-annotated boundaries (for example BSDS500).
- The satellite results use one fixed parameter set, which is too permissive for very textured scenes such as the airfield and the city centre.

---

## Team

Aditya, Pranav, Mahima and Sahithi

## References

1. D. Marr and E. Hildreth, "Theory of edge detection," *Proc. R. Soc. Lond. B*, 1980.
2. A. P. Witkin, "Scale-space filtering," *IJCAI*, 1983.
3. F. Bergholm, "Edge focusing," *IEEE TPAMI*, 1987.
4. J. Canny, "A computational approach to edge detection," *IEEE TPAMI*, 1986.
