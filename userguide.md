# Zero-Crossing Edge Detector with Coarse-to-Fine Tracking

**GNR 607 course project, IIT Bombay**
Aditya Gavali (23B4213), Pranav Rathi (23B0622), Mahima Sahu (23B2231), Sahithi (23B2159)

This program finds the edges (outlines) in a picture, for example the borders of buildings, roads, rivers or coastlines in a satellite image. You choose a picture, choose the settings in a window, press **Run**, and look at the results. No programming is needed.

---

## 1. What does it do? (in plain words)

An edge is a place where the brightness changes quickly. To find edges, the program first blurs the picture a little. The amount of blur is called **sigma** (the Greek letter σ).

* A **small sigma** (1) keeps fine detail and finds edges at exactly the right place, but it also picks up noise and texture, so the result is messy.
* A **large sigma** (5) ignores small details and finds only the big, important edges, but their positions are less precise.

The program uses both. It finds edges at sigma = 5, then follows each edge down through sigma = 4, 3, 2 and finally 1. This is called **coarse-to-fine tracking**. The result keeps the clean structure of the large sigma and the accurate position of the small sigma.

You can also ask for a plain edge map at one sigma you choose yourself (the "user sigma").

---

## 2. What is in this folder?

| Item | What it is |
|---|---|
| `edge_gui.py` | The program with the window (start here). |
| `run_gui.bat` | Double-click launcher for Windows. |
| `run_gui.sh` | Launcher for Mac / Linux. |
| `requirements.txt` | The list of Python libraries the program needs. |
| `edge_detector.py` | The detection code. It can also be used from the command line. |
| `build_exe.bat` | Optional: builds a single `EdgeDetector.exe` for Windows. |
| `samples/` | Test images, including simulated satellite scenes. |
| `make_synthetic_satellite.py` | Creates the simulated satellite scenes in `samples/`. |
| `Image_1.jpeg` ... `Image_9.jpeg` | Ordinary photographs used in the project. |
| `GNR607_ZeroCrossing_CoarseToFine.ipynb` | Jupyter notebook with the full explanation, experiments and graphs. |
| `report/` | The project report (PDF and LaTeX source). |
| `gui_results/` | Results we obtained by running the program on four real satellite / aerial images. |
| `outputs/` | Results of the notebook and the command-line program. |

---

## 3. Before you start: install Python (one time only)

You need **Python 3.9 or newer**. Check whether you already have it:

1. Press the Windows key, type `cmd`, press Enter.
2. Type `python --version` and press Enter.
3. If you see something like `Python 3.11.5`, skip to section 4. If you see an error such as *"Python was not found"*, install Python:

**Installing Python on Windows**

1. Go to https://www.python.org/downloads/ and download the latest Python 3 installer.
2. Run the installer. On the **first screen, tick the box "Add python.exe to PATH"**. This is the most commonly missed step.
3. Click **Install Now** and wait until it finishes. (Do not remove "tcl/tk and IDLE" if you choose Custom install, because the window needs it.)
4. Close and reopen the `cmd` window, and check `python --version` again.

If you use **Anaconda**, you already have everything except possibly OpenCV. Open **Anaconda Prompt** and follow section 4.

---

## 4. Start the program

### Windows (easiest)

1. Unzip the whole folder somewhere (for example the Desktop). **Do not run the program from inside the zip file**; extract it first.
2. Open the folder and **double-click `run_gui.bat`**.
3. A black window opens. The first time it installs the required libraries, which needs internet and takes about a minute. Leave this black window open while you use the program, because closing it closes the program.
4. The window **"GNR 607 - Zero-crossing edge detector ..."** appears. You are ready.

### Windows (manual way, if the double-click does not work)

1. Open the unzipped folder in File Explorer, click on the address bar, type `cmd` and press Enter. A black window opens in that folder.
2. Type these two lines, pressing Enter after each:

```
python -m pip install -r requirements.txt
python edge_gui.py
```

### Mac / Linux

Open a terminal in the unzipped folder and run:

```
python3 -m pip install -r requirements.txt
python3 edge_gui.py
```

(Or run `sh run_gui.sh`.) On some Linux systems you must first install tkinter: `sudo apt install python3-tk`.

---

## 5. Using the window, step by step

**First run (takes two minutes):**

1. Click **Open image...** (top left) and choose `samples/sat_01_urban_grid.jpg`. You can choose any PNG, JPG or TIFF image from anywhere on your computer.
2. Leave all settings as they are.
3. Click **Run**. A progress bar moves for a few seconds.
4. In the **Results** list (middle), click **FINAL tracked (5 -> 1)** to see the main result. Click **Raw vs tracked (side by side)** to compare the messy single-sigma-1 result with the cleaned-up tracked result.
5. Check the bar at the bottom. For this sample image it should say about: *single sigma 2: 6.89% edge pixels | raw sigma 1: 7.30% -> tracked 5->1: 6.07%*. If you see this, everything works correctly.
6. Click **Save results...**, choose a folder, and all the pictures are saved there.

### The settings, explained

**What to compute**
* *Single sigma (user-specified)*: one edge map at the sigma you type.
* *Coarse-to-fine tracking*: the sigma 5 to 1 tracking described above.
* *Both (recommended)*: does both.

**Single-sigma detector**
* *Sigma*: blur used for the single edge map. Smaller gives more detail and more noise. Typical range 1 to 5.

**Coarse-to-fine schedule**
* *Start sigma (coarse)*: where tracking begins. Default 5.
* *End sigma (fine)*: where tracking ends. Default 1.
* *Step*: how much sigma decreases each time. Default 1 (so it goes 5, 4, 3, 2, 1). Start must be at least as large as End.
* *or custom list*: type your own decreasing list, e.g. `5, 3.5, 2, 1`. If this box is filled, it is used instead of the three boxes above. Leave it empty to use Start/End/Step.

**Thresholds and tracking**
* *T_high (start edge)*, default 0.10: an edge must have at least this contrast (on a 0 to 1 brightness scale) to **begin**. Raise it to keep only strong edges.
* *T_low (continue edge)*, default 0.05: once an edge has begun, weaker parts are accepted down to this contrast. T_low must not be larger than T_high.
* *Min edge length (px)*, default 10: edge pieces shorter than this are thrown away. Raise it to remove small specks.
* *Tracking radius (px)*, default 1: how far (in pixels) an edge may move between one sigma and the next while being followed.
* *Carry-forward lost coarse edges*: soft or blurry edges fade away at small sigma. When this is ticked, such edges are kept where they were last seen instead of being deleted. This keeps more edges but they are less accurately placed.

**Pre-processing (satellite images)**
* *Contrast stretch (hazy images)*: stretches the brightness range. Use it for hazy, foggy or low-contrast images. Without it such images can give almost no edges.
* *Max image side, px (0 = full)*: shrinks very large images before processing so the program runs faster. For example, type `1200` for a 3600 x 3600 image. `0` means use the full size.

**Buttons**
* **Run**: process the image with the current settings. Change a setting and press Run again to try other values.
* **Reset**: put every setting back to its default value.
* **Save results...**: write all results to a folder you choose (see section 6).

**Results list and viewer.** Click any name to show it. The *Edges* option below the list switches between black edges on white and white edges on black. The **Overlay on image** view draws the final edges in red on top of your picture.

---

## 6. What gets saved

Clicking **Save results...** creates a new folder named `<image name>_edges_<date>_<time>` inside the folder you chose. It contains:

| File | Meaning |
|---|---|
| `final_tracked_5_to_1.png` | The main result: tracked edges (black on white). |
| `overlay_on_image.png` | Final edges drawn in red on your image. |
| `raw_vs_tracked_side_by_side.png` | Plain finest-sigma result (left) and tracked result (right). |
| `tracked_sigma_5.png` ... `tracked_sigma_1.png` | Tracked edges after each step. |
| `raw_sigma_5.png` ... `raw_sigma_1.png` | Edges found at each sigma on its own, without tracking. |
| `user_sigma_<value>.png` | Edge map for the sigma you typed (if selected). |
| `edge_density.csv` | The percentage of pixels that are edges for every map. |
| `parameters.txt` | The exact settings used, so the run can be repeated. |

Note on **edge density**: it is the percentage of the picture's pixels that are marked as edge. A very high value (for example more than 25%) means the picture is full of texture and the result is cluttered; see the tips below.

---

## 7. Tips for good results

* **Too many edges / cluttered result:** raise *T_high* (for example 0.15 or 0.20) and/or *Min edge length* (for example 20 or 30). Textured images such as forests, rooftops and dense cities need this.
* **Too few edges / missing edges:** lower *T_high* and *T_low*, or tick *Carry-forward*.
* **Hazy or flat-looking image:** tick *Contrast stretch*.
* **Very large image or slow run:** set *Max image side* to 1200 to 1600.
* **Colour or multi-band satellite files (.tif):** 16-bit and multi-band TIFFs open directly. The first three bands are used as colour.
* **Noisy image:** keep the default start sigma of 5. A larger start sigma (for example 6 or 7) removes more noise.

---

## 8. Test images in `samples/`

These are **simulated satellite-style scenes, not real satellite photographs**. They were generated by `make_synthetic_satellite.py` so that the software can be tested without downloading data.

| File | What it tests |
|---|---|
| `sat_01_urban_grid.jpg` | Sharp man-made edges (roads, buildings): the basic check |
| `sat_02_airport.jpg` | Long straight runways and taxiways |
| `sat_03_port.jpg` | A port with piers, ships and containers |
| `sat_04_river_fields.jpg` | Natural boundaries: river, fields, forest |
| `sat_05_coastline.jpg` | Soft, low-contrast coastline |
| `sat_06_multiband_4band.tif` | 4-band 16-bit file (blue, green, red, near-infrared) |
| `sat_07_panchromatic.png` | Single-channel greyscale |
| `sat_08_hazy_noisy.jpg` | Haze and noise: compare with and without *Contrast stretch* |
| `sat_09_large_3600px.jpg` | Very large image: use *Max image side* = 1200 |

For real satellite imagery, free sources are NASA Earth Observatory (https://earthobservatory.nasa.gov), USGS EarthExplorer (https://earthexplorer.usgs.gov) and the Copernicus Browser (https://browser.dataspace.copernicus.eu). Download a JPG or PNG preview and open it in the program.

---

## 9. Results we obtained on real satellite images (`gui_results/`)

We ran the program with the default settings on four real satellite or aerial images. Each sub-folder contains the final edge map, the red overlay, the side-by-side comparison, the density table and the settings used. The input images are not included.

| Folder | Scene | Raw sigma 1 density | Tracked density | Reduction |
|---|---|---|---|---|
| `A_coastal_suburb` | coast, buildings, roads | 10.64 % | 6.30 % | 1.69 x |
| `B_airfield_settlement` | airfield and houses | 56.00 % | 27.11 % | 2.07 x |
| `C_snow_mountains` | snow and shadows | 14.46 % | 7.76 % | 1.86 x |
| `D_city_centre` | dense city | 40.01 % | 17.83 % | 2.24 x |

In all four, tracking removes roughly half of the edge pixels that the single sigma = 1 detector marks, mostly fine texture. The report (section "Satellite and aerial images through the application") discusses these results.

---

## 10. Other ways to use the code

**Command line** (no window; processes one or more images in one go):

```
python edge_detector.py samples/sat_01_urban_grid.jpg --sigma 2.5
python edge_detector.py Image_1.jpeg Image_8.jpeg --sigma 1.5 --carry-forward
```

Results are written to a folder called `outputs/<image name>/`, and a summary of edge densities to `outputs/edge_density_summary.csv`.

**Notebook.** `GNR607_ZeroCrossing_CoarseToFine.ipynb` contains the mathematics, all experiments and graphs. Open it with Jupyter (`python -m pip install notebook`, then `jupyter notebook`) and use *Run all*.

**Single-file Windows program.** Double-click `build_exe.bat` (needs internet once). It creates `dist\EdgeDetector.exe`, which can be copied to another Windows computer and run without installing Python.

---

## 11. Troubleshooting

| Problem | What to do |
|---|---|
| Black window says *"Python was not found"* | Python is not installed or not on the PATH. Install it as in section 3 and tick **Add python.exe to PATH**. |
| Black window says *"No module named tkinter"* | Reinstall Python from python.org and keep **tcl/tk** selected. On Linux: `sudo apt install python3-tk`. |
| *"No module named cv2"* / pip errors | There is no internet or pip failed. Connect to the internet, then run `python -m pip install -r requirements.txt` again. |
| The window opens and closes at once | Run it the manual way (section 4) so the error message stays visible. |
| *"OpenCV could not decode this file"* | The file is not a normal image, or is damaged. Convert it to PNG or JPG and try again. |
| The result is almost empty | Lower *T_high* to 0.05 and *T_low* to 0.03, tick *Contrast stretch*, or tick *Carry-forward*. |
| The result is full of tiny edges | Raise *T_high*, raise *Min edge length*, or use a larger start sigma. |
| The program is slow or the window freezes for a while | The image is very large. Set *Max image side* to 1200. |
| *"T_low must not exceed T_high"* | Make T_low smaller than or equal to T_high. |
| *"Start sigma must be >= end sigma"* | Tracking goes from coarse (large) to fine (small). Swap the two values. |
| Windows says the file is unsafe / SmartScreen warning | The program is a plain Python script. Choose *More info* then *Run anyway*, or run it with the manual commands. |

---

## 12. Technical summary (for the curious)

* The edge detector is the **Laplacian of Gaussian (LoG)** zero-crossing detector of Marr and Hildreth, with a scale-normalised response (sigma squared times the LoG) so that thresholds mean the same at every sigma.
* A zero-crossing is a place where the LoG response changes sign. Its strength is converted into an estimate of the edge contrast (edge height) that does not depend on sigma, and edges are kept with two-threshold hysteresis (*T_high* to start, *T_low* to continue).
* **Coarse-to-fine tracking (edge focusing)**, after Bergholm: edges are detected at the largest sigma. At each smaller sigma, only zero-crossings within *Tracking radius* pixels of a previously tracked edge are kept.
* Full derivations, experiments and limitations are in `report/GNR607_ZeroCrossing_Report.pdf` and in the notebook.
