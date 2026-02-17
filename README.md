# SHARD: Size & Heatmap Analysis of Replicate Data

**SHARD** is a two-part workflow for analyzing crystal fragmentation in microscopy studies. It combines automated image processing (ImageJ/Fiji) with publication-quality data visualization (Python).

## Workflow Overview

1.  **Extract Data (ImageJ):** Process raw TIF images to measure crystal size and concentration.
2.  **Merge Data:** Compile individual CSV outputs into a master Excel file.
3.  **Visualize (Python):** Generate heatmaps, violin plots, and concentration stats.

---

## Part 1: Image Processing (ImageJ/Fiji)

The `SHARD_v1.0.ijm` macro processes raw `.tif` micrographs to extract crystal dimensions and field volumes.

### Usage
1.  Open **Fiji (ImageJ)**.
2.  Drag and drop `macros/SHARD_v1.0.ijm` into Fiji and click **Run**.
3.  **Select Input Directory:** Choose the folder containing your raw `.tif` files.
4.  **Select Output Directory:** Choose where to save the results.
5.  **Configure Settings:**
    * *Magnification:* Sets the pixel-to-micron scale (100x or 40x).
    * *Threshold Method:* Algorithm for crystal detection (default: Triangle).
    * *Chamber Depth:* Used to calculate "Crystals per mL" (default: 100 µm).
    * *Cropping:* The macro pauses for you to manually draw a box around the valid field of view for each image.

### Output
* **CSVs:** One measurement file per image.
* **Masks:** Binary images showing what was detected (for quality control).
* **Crops:** The specific region of interest you selected.

---

## Part 2: Data Preparation

The Python script requires a **single Excel file** containing all the data from the ImageJ step.

1.  Combine all the CSV files generated in Part 1 into a single Excel file (`.xlsx`).
2.  Name this file ending in `_ImageJ_Merged.xlsx` (e.g., `ProteinA_ImageJ_Merged.xlsx`).
3.  Ensure the file contains a column named `Time_Point` (e.g., "30s", "60s") corresponding to your experiment.

> **Note for SEM Data:** If you have manual SEM analysis, format it similarly in an Excel file ending in `_SEM_Manual_Analysis.xlsx`.

---

## Part 3: Visualization (Python)

The `shard_mapper.py` script generates publication-ready figures from the merged Excel files.

### Installation
1.  Install Python 3.8+.
2.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```

### Usage
Run the script pointing to the folder containing your merged Excel files:

```bash
python shard_mapper.py "path/to/your/data_folder"