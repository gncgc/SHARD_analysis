macro "SHARD v1.0 (Size & Heatmap Analysis of Replicate Data)" {

    inputDir  = getDirectory("Choose Input Folder (raw .tif)");
    outputDir = getDirectory("Choose Output Folder (CSVs + masks)");
    File.makeDirectory(outputDir);

    Dialog.create("Settings");
    Dialog.addChoice("Magnification:", newArray("100x", "40x"), "40x");
    Dialog.addChoice("Threshold Method:", newArray("Otsu", "Triangle", "Yen", "Default", "Huang"), "Triangle");
    Dialog.addCheckbox("Fill Holes?", true);
    Dialog.addNumber("Max Crystal Size (um^2):", 50.00);
    Dialog.addSlider("Min Circularity:", 0.00, 1.00, 0.20);
    Dialog.addNumber("Chamber depth (um):", 100.0);
    Dialog.addCheckbox("Save cropped images (CROP_*.tif)?", true);
    Dialog.show();

    mag      = Dialog.getChoice();
    thMethod = Dialog.getChoice();
    doFill   = Dialog.getCheckbox();
    maxSize  = Dialog.getNumber();
    minCirc  = Dialog.getNumber();
    depth_um = Dialog.getNumber();
    saveCrop = Dialog.getCheckbox();

    if (mag == "100x") scale = 0.0565;
    else               scale = 0.1427;

    list = getFileList(inputDir);
    setBatchMode(false);

    for (i = 0; i < list.length; i++) {

        if (!endsWith(toLowerCase(list[i]), ".tif")) continue;

        open(inputDir + list[i]);
        originalTitle = getTitle();

        setTool("rectangle");
        waitForUser("Crop", "Draw crop box for: " + originalTitle + "\nClick OK to continue.");
        if (selectionType() != -1) run("Crop");
        if (saveCrop) saveAs("Tiff", outputDir + "CROP_" + list[i]);

        run("Set Scale...", "distance=1 known=" + scale + " unit=um");

        wpx = getWidth();
        hpx = getHeight();
        field_w_um = wpx * scale;
        field_h_um = hpx * scale;
        field_area_um2 = field_w_um * field_h_um;
        field_vol_ml   = field_area_um2 * depth_um * 1e-12;

        run("8-bit");
        run("Enhance Contrast...", "saturated=0.3");
        setAutoThreshold(thMethod);
        run("Convert to Mask");
        if (doFill) run("Fill Holes");
        run("Open");
        saveAs("Tiff", outputDir + "MASK_" + list[i]);

        run("Set Measurements...", "area display redirect=None decimal=3");

        run("Analyze Particles...", "size=0-Infinity circularity=0.00-1.00 show=Nothing clear");
        n_all = nResults;
        area_all = 0;
        n_small = 0; area_small = 0;
        n_large = 0; area_large = 0;

        for (r = 0; r < n_all; r++) {
            a = getResult("Area", r);
            area_all += a;
            if (a < 0.5)    { n_small++; area_small += a; }
            if (a > maxSize){ n_large++; area_large += a; }
        }

        run("Clear Results");

        run("Analyze Particles...",
            "size=0.5-" + maxSize + " circularity=" + minCirc + "-1.00 show=Overlay display exclude clear");

        n_kept = nResults;
        area_kept = 0;
        for (r = 0; r < n_kept; r++) area_kept += getResult("Area", r);

        for (r = 0; r < n_kept; r++) {
            setResult("Image_File",            r, list[i]);
            setResult("Field_Width_px",        r, wpx);
            setResult("Field_Height_px",       r, hpx);
            setResult("Field_Area_um2",        r, field_area_um2);
            setResult("Chamber_Depth_um",      r, depth_um);
            setResult("Field_Volume_mL",       r, field_vol_ml);

            setResult("N_all_detected",        r, n_all);
            setResult("Area_all_detected_um2", r, area_all);

            setResult("N_small_lt0p5",         r, n_small);
            setResult("Area_small_lt0p5_um2",  r, area_small);

            setResult("N_large_gtMax",         r, n_large);
            setResult("Area_large_gtMax_um2",  r, area_large);

            setResult("N_kept_strict",         r, n_kept);
            setResult("Area_kept_strict_um2",  r, area_kept);
        }

        updateResults();
        saveAs("Results", outputDir + replace(list[i], ".tif", "") + ".csv");
        close();
    }

    showMessage("Done!",
        "Saved strict results + field volume + excluded tracking.\n" +
        "Concentration calculations must use Field_Volume_mL (varies with crop).");
}