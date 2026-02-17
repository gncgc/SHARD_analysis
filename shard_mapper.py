#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
SHARD_mapper: Size & Heatmap Analysis of Replicate Data (Plotting Utility)

Description:
    This script processes paired datasets from Light Microscopy (LM) and Scanning Electron 
    Microscopy (SEM) fragmentation studies. It automatically pairs Excel files based on 
    filename conventions and generates publication-quality figures characterizing crystal 
    size distributions and concentrations over time.

Key Features:
    - **Automated Pairing**: Matches files ending in `_ImageJ_Merged.xlsx` (LM) with 
      `_SEM_Manual_Analysis.xlsx` (SEM).
    - **Unified Styling**: Applies consistent "Paper Style" (clean fonts, dashed grids) 
      across all figure types.
    - **Distinct Visuals**: Uses specific "Cool" (LM) and "Warm" (SEM) colormaps to 
      visually distinguish modalities.
    - **Robust Parsing**: Handles variations in column naming (e.g., "Area", "Area_um2") 
      and timepoint formatting.

Input Requirements:
    - Input directory must contain Excel files (.xlsx).
    - Files must contain columns for 'Time_Point' (e.g., "30s", "60s") and 'Area' (µm²).
    - LM files require field dimensions/volume for concentration calculations.

Output:
    - Creates a `FIGURES_FINAL_V2` directory with subfolders for each protein/sample.
    - Generates:
        1. Heatmaps (Time-resolved size distributions).
        2. Violin Plots (Crystal concentration per mL).
        3. Violin Plots (Raw counts per micrograph).

Author: [Your Name/Lab Name]
Version: 1.0.0
License: MIT
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Dict, Optional, List

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

# =========================
# CONFIGURATION
# =========================
# Experimental timepoints expected in the raw data.
TIMEPOINTS = ["30s", "45s", "60s", "75s", "90s", "105s"]
RANDOM_SEED = 42

# Sheet name preference in Excel files (defaults to first sheet if not found)
SHEET_PREFERRED = "Raw_Data"

# Bin edges for size distribution heatmaps (in µm²).
# Small bins focus on fine fragmentation; Large bins capture aggregates.
HEATMAP_EDGES_SMALL = np.array([0.65, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0])
HEATMAP_EDGES_LARGE = np.array([0.65, 5.0, 10.0, 15.0, 20.0, 25.0, 30.0])

# Outlier filtering: Maximum crystals per micrograph allowed for LM Heatmaps 
# to prevent overcrowding artifacts.
MAX_CRYSTALS_LM_HEATMAP = 400

# Regex for normalizing timepoint strings (handles "30 s", "30s", etc.)
TIME_RE = re.compile(r"(\d+)\s*s", re.IGNORECASE)

# Flexibility: Candidate column names for identifying unique images
IMAGE_ID_CANDIDATES = [
    "Image_File", "SourceFile", "Filename", "File", "Image",
    "Micrograph", "ImageID", "MicrographID", "Micrograph_ID"
]

# -------------------------
# COLOR MAPS
# -------------------------
# Custom colormaps designed for scientific clarity and modality distinction.

# LM: Cool transition (Yellow -> Green -> Teal -> Blue)
# Used for Light Microscopy data to indicate lower resolution/larger field of view context.
HEATMAP_COLORS_LM = [
    "#feffda", "#fcffd8", "#fafed3", "#f8fdce", "#f6fcc9", "#f4fdc5", "#f1fcc0", "#effbbb",
    "#ecfab7", "#e9f8b7", "#e5f5b7", "#e1f3b7", "#dcf1b8", "#d8f0b8", "#d3eeb7", "#cfecb8",
    "#cae9b8", "#c2e5b8", "#bae1b9", "#b2deba", "#abdaba", "#a3d6ba", "#9bd3bb", "#93cebb",
    "#8ccabc", "#86c8bd", "#7fc4be", "#7ac2be", "#73bec0", "#6ebbc0", "#6ab8c1", "#64b5c2",
    "#5eb1c3", "#5aabc2", "#57a8c1", "#54a3c0", "#509ec0", "#4d99bf", "#4993bf", "#4790bd",
    "#448abc", "#4182b8", "#417eb6", "#3e75b2", "#3d70af", "#3b69ac", "#3961a9", "#385ca7",
    "#3655a3", "#3550a1", "#344c9f", "#32459b", "#324098", "#303995", "#303493", "#2f2f91",
    "#2c2b8b", "#292884", "#24247b", "#212375", "#1e206d", "#191d65", "#171c5f", "#35396d"
]

# SEM: Warm transition (Pale Yellow -> Orange -> Red -> Deep Burgundy)
# Used for SEM data to highlight high-resolution structural details.
HEATMAP_COLORS_SEM = [
    "#fff7ec", "#fee8c8", "#fdd49e", "#fdbb84", "#fc8d59", "#ef6548", "#d7301f", "#b30000",
    "#990000", "#800000", "#660000", "#4d0000", "#330000"
]

HEATMAP_CMAP_LM = LinearSegmentedColormap.from_list("lm_cool", HEATMAP_COLORS_LM, N=256)
HEATMAP_CMAP_SEM = LinearSegmentedColormap.from_list("sem_warm", HEATMAP_COLORS_SEM, N=256)


# =========================
# STYLING
# =========================
def set_paper_style():
    """
    Sets global matplotlib parameters to match the reference scientific style.
    Includes: Clean sans-serif fonts, high DPI, dashed grids, and defined frame properties.
    """
    plt.rcParams.update({
        "figure.dpi": 150,
        "savefig.dpi": 300,
        
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "Helvetica"],
        "font.size": 11,
        "axes.titlesize": 13,
        "axes.titleweight": "bold",
        "axes.labelsize": 11,
        "legend.fontsize": 10,
        
        "axes.grid": True,
        "grid.color": "#D9D9D9",
        "grid.linestyle": "--",
        "grid.linewidth": 0.8,
        "grid.alpha": 0.8,
        
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.spines.top": True,
        "axes.spines.right": True,
        "axes.edgecolor": "#B0B0B0",
        "axes.linewidth": 1.2,
        
        "xtick.direction": "out",
        "ytick.direction": "out",
        "xtick.major.size": 4,
        "ytick.major.size": 4,
        "xtick.color": "#303030",
        "ytick.color": "#303030",
    })

def apply_axes_style(ax):
    """Enforces specific spine visibility and colors for individual subplots."""
    for side in ["left", "right", "top", "bottom"]:
        ax.spines[side].set_visible(True)
        ax.spines[side].set_color("#B0B0B0")
        ax.spines[side].set_linewidth(1.2)
    ax.set_axisbelow(True)

def add_legend_inside(ax, handles, labels):
    """
    Places the legend outside the axes (top-right) to maximize data visibility
    and prevent overlap with plot elements.
    """
    if not handles: return
    ax.legend(
        handles, labels, 
        frameon=True, framealpha=1.0, edgecolor="#B0B0B0",
        loc="upper left", bbox_to_anchor=(1.02, 1.0), handlelength=1.5
    )

def _base_ax_setup(ax, title: str, xlabel: str, ylabel: str):
    """Standardizes title formatting and label placement."""
    # Enforce capitalization consistency for specific protein names if needed
    clean_title = title.replace("Vim2", "VIM2")
    ax.set_title(clean_title, pad=12)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    apply_axes_style(ax)

def safe_mkdir(p: Path):
    """Creates directory path if it doesn't exist."""
    p.mkdir(parents=True, exist_ok=True)


# =========================
# DATA PROCESSING
# =========================
def normalize_timepoint_str(x: str) -> str:
    """Standardizes time strings (e.g. '30 s' -> '30s')."""
    m = TIME_RE.search(str(x).strip())
    return f"{int(m.group(1))}s" if m else str(x)

def read_excel_safe(path: Path) -> pd.DataFrame:
    """Reads Excel files, handling potential whitespace in headers."""
    try:
        df = pd.read_excel(path, sheet_name=SHEET_PREFERRED)
    except Exception:
        df = pd.read_excel(path, sheet_name=0)
    df.columns = [str(c).strip() for c in df.columns]
    return df

def preprocess_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    Cleans raw dataframe:
    1. Normalizes timepoints.
    2. Identifies and extracts the 'Area' column (fuzzy matching).
    3. Filters out invalid measurements.
    """
    if "Time_Point" not in df.columns:
        raise ValueError("Missing 'Time_Point' column.")
    
    df = df.copy()
    df["Time_Point"] = df["Time_Point"].map(normalize_timepoint_str)
    df = df[df["Time_Point"].isin(TIMEPOINTS)].copy()

    # Robust Area column detection (handles 'Area', 'Area_um2', etc.)
    col = None
    possible_names = ["Area_um2", "Area", "area", "Area (um^2)"]
    
    # 1. Exact match preferred
    for c in df.columns:
        if c in possible_names:
            col = c
            break
            
    # 2. Fuzzy match if exact match fails
    if not col:
        col = next((c for c in df.columns if "area" in c.lower()), None)

    if not col: 
        raise ValueError(f"Missing Area column. Available columns: {df.columns.tolist()}")
    
    df["Area_um2"] = pd.to_numeric(df[col], errors="coerce")
    df = df[np.isfinite(df["Area_um2"]) & (df["Area_um2"] > 0)].copy()
    return df

def get_image_id_col(df: pd.DataFrame) -> str:
    """Identifies the column used to group individual micrographs."""
    cols_lower = {c.lower(): c for c in df.columns}
    for cand in IMAGE_ID_CANDIDATES:
        if cand.lower() in cols_lower: return cols_lower[cand.lower()]
    raise ValueError("No valid Image ID column found.")

def get_concentration_data(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculates crystal concentration (Crystals per mL).
    Requires field volume information (calculated from image dimensions + chamber depth).
    """
    img_col = get_image_id_col(df)
    cols_lower = {c.lower(): c for c in df.columns}
    
    vol_col = next((cols_lower[k] for k in ["field_volume_ml", "volume_ml", "imaged_volume_ml"] if k in cols_lower), None)
    
    # Fallback: Calculate volume if area and depth are present but volume column is missing
    if not vol_col and "field_area_um2" in cols_lower and "chamber_depth_um" in cols_lower:
        df["_vol"] = (pd.to_numeric(df[cols_lower["field_area_um2"]], errors="coerce") * pd.to_numeric(df[cols_lower["chamber_depth_um"]], errors="coerce") * 1e-12)
        vol_col = "_vol"

    if not vol_col: return pd.DataFrame()

    df = df[pd.to_numeric(df[vol_col], errors="coerce") > 0].copy()
    g = df.groupby(["Time_Point", img_col], observed=True)
    out = g.size().rename("N_crystals").reset_index()
    out["volume_mL"] = g[vol_col].first().values
    out["crystals_per_mL"] = out["N_crystals"] / out["volume_mL"]
    return out[np.isfinite(out["crystals_per_mL"])]

def get_counts_per_micrograph(df: pd.DataFrame, strict_filter: bool = True) -> pd.DataFrame:
    """Returns raw count of crystals per micrograph (optionally filtered for outliers)."""
    img_col = get_image_id_col(df)
    stats = df.groupby(["Time_Point", img_col], observed=True).size().rename("N_crystals").reset_index()
    return stats[stats["N_crystals"] < 400].copy() if strict_filter else stats


# =========================
# PLOTTING FUNCTIONS
# =========================
def plot_violin_concentration(conc_df: pd.DataFrame, title: str, out_path: Path, y_limit: Optional[float] = None):
    """Generates a violin plot for crystal concentration (per mL) over time."""
    fig, ax = plt.subplots(figsize=(8.5, 5))
    rng = np.random.default_rng(RANDOM_SEED)
    data, x_pos = [], []
    for i, tp in enumerate(TIMEPOINTS):
        vals = conc_df.loc[conc_df["Time_Point"] == tp, "crystals_per_mL"].dropna().values
        data.append(vals)
        x_pos.append(i)

    parts = ax.violinplot(data, positions=x_pos, widths=0.75, showextrema=False)
    for pc in parts['bodies']: pc.set_facecolor('#5F9EA0'); pc.set_alpha(0.25); pc.set_linewidth(0)

    # Add jittered scatter points for raw data visualization
    handles, labels, means = [], [], []
    for i, vals in enumerate(data):
        if len(vals) == 0: means.append(np.nan); continue
        jitter = rng.uniform(-0.1, 0.1, size=len(vals))
        sc = ax.scatter(np.full_like(vals, i) + jitter, vals, s=20, alpha=0.7, color="#2F4F4F", marker='o', edgecolors='none')
        if i == 0: handles.append(sc); labels.append("Micrographs")
        means.append(np.mean(vals))

    ln, = ax.plot(x_pos, means, marker='o', color='#B22222', lw=2, markersize=6, label="Mean")
    handles.append(ln); labels.append("Mean")

    ax.set_xticks(x_pos); ax.set_xticklabels(TIMEPOINTS)
    if y_limit: ax.set_ylim(0, y_limit)
    else: ax.set_ylim(bottom=0)
    
    _base_ax_setup(ax, title, "Time point", "Concentration (crystals / mL)")
    add_legend_inside(ax, handles, labels)
    fig.tight_layout(); fig.savefig(out_path, bbox_inches="tight"); plt.close(fig)

def plot_crystals_per_micrograph_violin_filtered(df: pd.DataFrame, title: str, out_path: Path, y_limit: Optional[float] = None):
    """Generates a violin plot for raw crystal counts per image (QC metric)."""
    stats = get_counts_per_micrograph(df, strict_filter=True)
    fig, ax = plt.subplots(figsize=(8.5, 5))
    rng = np.random.default_rng(RANDOM_SEED)

    x_map = {tp: i for i, tp in enumerate(TIMEPOINTS)}
    stats["x_idx"] = stats["Time_Point"].map(x_map)
    stats = stats.dropna(subset=["x_idx"])
    
    data_list = [stats.loc[stats["x_idx"] == i, "N_crystals"].values for i in range(len(TIMEPOINTS))]
    parts = ax.violinplot(data_list, positions=range(len(TIMEPOINTS)), widths=0.75, showextrema=False)
    for pc in parts['bodies']: pc.set_facecolor('#5F9EA0'); pc.set_alpha(0.25); pc.set_linewidth(0)

    handles, labels, means = [], [], []
    for i, vals in enumerate(data_list):
        if len(vals) == 0: means.append(np.nan); continue
        xs = np.full(len(vals), i) + rng.uniform(-0.1, 0.1, size=len(vals))
        sc = ax.scatter(xs, vals, s=25, alpha=0.7, color="#2F4F4F", marker='o', edgecolors='none')
        if i == 0: handles.append(sc); labels.append("Micrographs (<400)")
        means.append(np.mean(vals))
    
    ln, = ax.plot(range(len(TIMEPOINTS)), means, marker='o', color='#4682B4', lw=2, linestyle='--', label="Mean")
    handles.append(ln); labels.append("Mean")

    ax.set_xticks(range(len(TIMEPOINTS))); ax.set_xticklabels(TIMEPOINTS)
    if y_limit: ax.set_ylim(0, y_limit)
    else: ax.set_ylim(bottom=0)

    _base_ax_setup(ax, title, "Time point", "Crystals per micrograph (N)")
    add_legend_inside(ax, handles, labels)
    fig.tight_layout(); fig.savefig(out_path, bbox_inches="tight"); plt.close(fig)

def generate_heatmap(df: pd.DataFrame, edges: np.ndarray, mode: str, title: str, out_path: Path, cmap, filter_lm_strict: bool = False):
    """
    Generates a heat map showing the evolution of crystal size distribution over time.
    X-axis: Time Points
    Y-axis: Crystal Area Bins
    Color:  Count or Percentage of crystals in that bin
    """
    img_col = get_image_id_col(df)
    
    # Optional strict filtering for LM (remove micrographs with suspiciously high counts)
    if filter_lm_strict:
        img_counts = df.groupby(["Time_Point", img_col]).size()
        # Ensure we actually have data before filtering
        if not img_counts.empty:
            valid_imgs = img_counts[img_counts < MAX_CRYSTALS_LM_HEATMAP].index
            if not valid_imgs.empty:
                df = df.set_index(["Time_Point", img_col]).loc[valid_imgs].reset_index()

    ylabels = [f"{edges[i+1]:g}–{edges[i]:g}" for i in range(len(edges)-2, -1, -1)]
    heatmap_matrix = np.zeros((len(edges)-1, len(TIMEPOINTS)))

    for t_idx, tp in enumerate(TIMEPOINTS):
        subset = df[df["Time_Point"] == tp]["Area_um2"].values
        counts, _ = np.histogram(subset, bins=edges)
        
        # Calculate percent or raw counts
        if mode == 'percent':
            total = counts.sum()
            col_vals = (counts / total * 100) if total > 0 else counts
        else:
            col_vals = counts
            
        # Flip vertically so high bins are at the top (matching ylabels)
        heatmap_matrix[:, t_idx] = col_vals[::-1]

    fig, ax = plt.subplots(figsize=(8.5, 6))
    ax.grid(False) 
    vmax = 100 if mode == 'percent' else None
    
    im = ax.imshow(heatmap_matrix, aspect='auto', cmap=cmap, vmin=0, vmax=vmax)
    ax.set_xticks(range(len(TIMEPOINTS))); ax.set_xticklabels(TIMEPOINTS)
    ax.set_yticks(range(len(ylabels))); ax.set_yticklabels(ylabels)
    
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Share (%)" if mode == 'percent' else "N crystals")
    cbar.outline.set_linewidth(1); cbar.outline.set_edgecolor("#B0B0B0")

    _base_ax_setup(ax, title, "Time point", "Crystal area bin (µm²)")
    fig.tight_layout(); fig.savefig(out_path, bbox_inches="tight"); plt.close(fig)


# =========================
# MAIN PIPELINE
# =========================
def main(folder: Path):
    """
    Main execution flow:
    1. Scan folder for pairs of LM and SEM Excel files.
    2. Load data and compute global Y-limits for consistent scaling.
    3. Generate all figures (Violins and Heatmaps).
    """
    if not folder.exists(): sys.exit("Error: Input folder does not exist.")
    
    # 1. Pair files based on suffix conventions
    pairs = {}
    for f in folder.glob("*_ImageJ_Merged.xlsx"):
        pairs.setdefault(f.stem.replace("_ImageJ_Merged", ""), {})["LM"] = f
    for f in folder.glob("*_SEM_Manual_Analysis.xlsx"):
        pairs.setdefault(f.stem.replace("_SEM_Manual_Analysis", ""), {})["SEM"] = f

    if not pairs: sys.exit("No matching Excel files found.")

    out_root = folder / "FIGURES_FINAL_V2"
    safe_mkdir(out_root); set_paper_style()

    print("--- PASS 1: Computing global limits ---")
    # We pre-calculate max values across ALL datasets to ensure all plots share the same Y-axis scale.
    loaded_data = {} 
    all_max_concs, all_max_counts = [], []

    for name, files in pairs.items():
        print(f"Loading {name}...")
        protein_data = {}
        if "LM" in files:
            try:
                df_lm = preprocess_df(read_excel_safe(files["LM"]))
                protein_data["LM"] = df_lm
                conc_df = get_concentration_data(df_lm)
                if not conc_df.empty: all_max_concs.append(conc_df["crystals_per_mL"].max())
                counts_df = get_counts_per_micrograph(df_lm, strict_filter=True)
                if not counts_df.empty: all_max_counts.append(counts_df["N_crystals"].max())
            except ValueError as e:
                print(f"Skipping LM for {name}: {e}")

        if "SEM" in files:
            try:
                df_sem = preprocess_df(read_excel_safe(files["SEM"]))
                protein_data["SEM"] = df_sem
                counts_df = get_counts_per_micrograph(df_sem, strict_filter=True)
                if not counts_df.empty: all_max_counts.append(counts_df["N_crystals"].max())
            except ValueError as e:
                print(f"Skipping SEM for {name}: {e}")

        loaded_data[name] = protein_data

    # Add 10% headroom to max values for aesthetics
    global_conc_ylim = max(all_max_concs) * 1.10 if all_max_concs else None
    global_counts_ylim = max(all_max_counts) * 1.10 if all_max_counts else None
    
    # Adjust edge case where limit falls in a specific awkward range
    if global_counts_ylim and 350 < global_counts_ylim < 400: global_counts_ylim = 410 

    print("\n--- PASS 2: Generating Figures ---")
    for name, data in loaded_data.items():
        print(f"Plotting: {name}")
        out_dir = out_root / name; safe_mkdir(out_dir)
        df_lm, df_sem = data.get("LM"), data.get("SEM")

        # --- LM FIGURES ---
        if df_lm is not None:
            conc_df = get_concentration_data(df_lm)
            if not conc_df.empty:
                plot_violin_concentration(conc_df, f"{name}: Crystal Density", out_dir / f"{name}_LM_Conc_Violin.png", global_conc_ylim)
            plot_crystals_per_micrograph_violin_filtered(df_lm, f"{name}: Crystals/Micrograph", out_dir / f"{name}_LM_Counts_Time_Filtered.png", global_counts_ylim)
            
            # Generate heatmaps for both small (fine) and large (aggregate) bin ranges
            for r_name, edges in [("Small", HEATMAP_EDGES_SMALL), ("Large", HEATMAP_EDGES_LARGE)]:
                for mode in ["count", "percent"]:
                    title = f"{name}: Time-Resolved Size Distribution"
                    generate_heatmap(df_lm, edges, mode, title, out_dir / f"{name}_LM_Heatmap_{r_name}_{mode.capitalize()}.png", HEATMAP_CMAP_LM, True)

        # --- SEM FIGURES ---
        if df_sem is not None:
            for r_name, edges in [("Small", HEATMAP_EDGES_SMALL), ("Large", HEATMAP_EDGES_LARGE)]:
                for mode in ["count", "percent"]:
                    title = f"{name}: Time-Resolved Size Distribution"
                    generate_heatmap(df_sem, edges, mode, title, out_dir / f"{name}_SEM_Heatmap_{r_name}_{mode.capitalize()}.png", HEATMAP_CMAP_SEM, False)
            plot_crystals_per_micrograph_violin_filtered(df_sem, f"{name}: Crystals/Micrograph", out_dir / f"{name}_SEM_Counts_Time_Filtered.png", global_counts_ylim)

    print(f"\nDone! Output saved to: {out_root}")

if __name__ == "__main__":
    if len(sys.argv) != 2: sys.exit("Usage: python shard_mapper.py /path/to/data_folder")
    main(Path(sys.argv[1]))