# Exposomics Data Processing Workflow

This document describes the end-to-end workflow used to process multi-batch LC-MS exposomics data. Unknowns are first identified by spectral matching in MS-DIAL. PFAS analytes are quantified in a negative-mode Skyline document using labeled internal standards and calibration curves. Suspected exposure analytes and MS-DIAL-identified unknowns are screened in a separate positive-mode Skyline document. After Skyline export, automated scripts apply quality filters, blank correction, and multi-batch integration.

---

## 1. MS-DIAL: Identification of Unknowns

**Software:** MS-DIAL 5.5.260817 ([SystemsOmicsLab/MsdialWorkbench release](https://github.com/systemsomicslab/MsdialWorkbench/releases/tag/MSDIAL-v5.5.260817))

Untargeted feature detection and spectral library matching are performed in MS-DIAL. Matches that meet spectral similarity thresholds are exported as a transition list and later imported into Skyline as Level 2 targets (see Section 4). The project parameters below were used for positive-mode data.

### Data Collection

- MS1 tolerance: 0.01 Da
- MS2 tolerance: 0.025 Da
- Retention time begin: 0 min
- Retention time range end: 14 min
- MS1 mass range begin: 70 Da
- MS1 mass range end: 1700 Da
- MS/MS mass range begin: 40 Da
- MS/MS mass range end: 1700 Da
- Execute retention time corrections: off
- Maximum number of isotopes: 6
- Maximum charged number: 2
- Consider Cl and Br elements: off

### Peak Detection

- Minimum peak height: 1000 amplitude
- Mass slice width: 0.1 Da
- Smoothing method: Linear weighted moving average
- Smoothing level: 3 scan
- Minimum peak width: 5 scan

### Spectrum Deconvolution

- Sigma window value: 0.5
- MS/MS abundance cut off: 0 amplitude
- MS/MS relative abundance cut off: 1%
- Exclude after precursor ion: on
- Keep the isotopic ions until: 5 Da
- Keep the isotopic ions w/o MS2Dec: off
- Run RT deconvolution: off

### Identification Libraries

Five libraries were searched. The first is a text library of *m/z* and retention time from authentic standards; the remaining four are MSP spectral libraries. Spectral matching parameters apply only to the MSP libraries.

| Library | Type | MS1 | MS2 | RT tol. | RT score | RT filter | Amp. rel. | Mass range | Dot/Wtd/Rev | Match % | Min |
|---------|------|-----|-----|---------|----------|-----------|-----------|------------|-------------|--------|-----|
| In-house text library of *m/z* + RT from authentic standards (labeled PFAS internal standards, N-alkyl-pyridinium RT indexing standards, and the suspect screening list) | Text | 0.005 Da | N/A | 0.5 min | on | off | N/A | N/A | N/A | N/A | N/A |
| In-house MS/MS spectral library acquired from standards | MSP | 0.005 Da | 0.025 Da | 100 min | off | off | 1% | 40–1000 Da | 800/800/800 | 25% | 3 |
| Public MS-DIAL MSP library | MSP | 0.005 Da | 0.025 Da | 100 min | off | off | 1% | 40–1700 Da | 800/800/800 | 25% | 3 |
| MSnLib Public Library | MSP | 0.005 Da | 0.025 Da | 100 min | off | off | 1% | 40–1700 Da | 800/800/800 | 25% | 3 |
| NIST23 MS/MS library (Proprietary) | MSP | 0.005 Da | 0.025 Da | 100 min | off | off | 1% | 40–1700 Da | 800/800/800 | 25% | 3 |

Positive-mode library sources:

- Public MS-DIAL MSP library — [https://systemsomicslab.github.io/compms/msdial/main.html#MSP](https://systemsomicslab.github.io/compms/msdial/main.html#MSP)
- MSnLib Public Library — [https://zenodo.org/records/13911806](https://zenodo.org/records/13911806)
- NIST23 MS/MS library (proprietary) — [https://www.nist.gov/programs-projects/nist23-updates-nist-tandem-and-electron-ionization-spectral-libraries](https://www.nist.gov/programs-projects/nist23-updates-nist-tandem-and-electron-ionization-spectral-libraries)

### Adduct Ions (Positive Mode Only)

The following adducts were enabled for positive-mode analysis. Negative-mode adducts are not listed here.

| Molecular species | Charge | Accurate mass (Da) |
|-------------------|--------|---------------------|
| [M+H]+ | 1 | 1.00782503207 |
| [M+NH4]+ | 1 | 18.03437413 |
| [M+Na]+ | 1 | 22.9897692809 |
| [M+CH3OH+H]+ | 1 | 33.03403978207 |
| [M+K]+ | 1 | 38.96370668 |
| [M+H−H2O]+ | 1 | −17.00273964793 |
| [M+H−2H2O]+ | 1 | −35.01330432793 |
| [M+2Na−H]+ | 1 | 44.97171352973 |
| [M−C6H10O4+H]+ | 1 | −145.05008376687 |
| [M−C6H10O5+H]+ | 1 | −161.04499838643 |
| [M−C6H8O6+H]+ | 1 | −175.02426294185 |
| [2M+H]+ | 1 | 1.00782503207 |
| [2M+Na]+ | 1 | 22.9897692809 |
| [M+2H]2+ | 2 | 2.01565006414 |
| [M+H+Na]2+ | 2 | 23.99759431297 |
| [M+H+K]2+ | 2 | 39.97153171207 |
| [M+2Na]2+ | 2 | 45.9795385618 |

### Alignment Parameters

- Reference file: Mid batch QC
- Retention time tolerance: 0.2 min
- MS1 tolerance: 0.015 Da
- Retention time factor: 0.5
- MS1 factor: 0.5
- Peak count filter: 0%
- N% detected in at least one group: 0%
- Remove features based on blank information: on
- Sample max / blank average: 5 fold change
- Keep ‘reference matched’ metabolite features: on
- Keep ‘suggested (w/o MS2)’ metabolite features: off
- Keep removable features and assign the tag: on
- Gap filling by compulsion: on
- Do alignment for ref.matched peaks only: off

### Exporting Filtered Alignment Results

After alignment, results are reviewed and exported for conversion into a Skyline transition list.

#### Open Alignment Results and Apply MS-CleanR Blank Ratio

1. Click the alignment results from the Alignment navigator.
2. Click the Alignment spot viewer tab.
3. Click the Data visualization → MS-CleanR peak filtering button.
4. Input Minimum blank ratio = 0.05.

#### Apply Filters to Alignment Features

Use the Peak spot navigator Display filter to restrict the view (for example, Ref. matched, MS2 acquired, Blank filter). Enable Display MS-CleanR filter to apply the blank ratio and other MS-CleanR criteria.

#### Inspect Results

- Open Show ion table to view the feature table.
- Click EIC of aligned spot to view extracted ion chromatograms. Right-click to re-integrate or re-align individual features where necessary.

#### Export Filtered Alignment Features

1. Click Export → Alignment result.
2. Check Filtering by current parameters.
3. Confirm the correct alignment file is selected.
4. Export as Long format (PeakMaster_*.txt tab-delimited).
5. Library matches are refined, and selected features are converted into a Skyline transition list for targeted re-integration.

---

## 2. Skyline Document Configuration

Two Skyline template documents are provided in the `skyline_templates` directory:

- `MOHD_Exposomics_Neg_w-PFAS-Quant.sky` — negative-mode document containing the PFAS quantitative transition list (with labeled internal standards) plus Level 2 IDs from MS-DIAL and other suspected analytes. PFAS are quantified using the calibration workflow in Section 3; the remaining targets are integrated as described in Section 4.
- `MOHD_Exposomics_Pos.sky` — positive-mode document containing the transition list for suspected analytes and Level 2 IDs. Integration follows the procedure in Section 4.

The following settings apply to both documents.

### Software

**Skyline-daily (64-bit) 26.1.1.159**

### Transition Settings

Configure Transition Settings on a blank Skyline document **before** importing any data or transition lists.

1. Open **Settings → Transition Settings → Full-Scan**.
2. Under **MS1 filtering**, set the following:
   - **Precursor mass analyzer**: Centroided
   - **Mass Accuracy**: 10 ppm
   - **Peaks**: 10
3. Click **OK**.
4. Save the Skyline document.

The **Peaks: 10** setting is required. It instructs Skyline to automatically include the expected isotopologues (M, M+1, M+2, …) when transitions are imported. These isotopologues are necessary for calculation of isotope distribution metrics (`Isotope Dot Product` and `Isotope Dist Rank`).

### Transition List Format

Transition lists are prepared in Excel and pasted into the Skyline Targets pane. The same column set is used for PFAS analytes, suspected exposure analytes, and MS-DIAL targets.

| Column | Purpose |
|--------|---------|
| Molecule List Name | Groups analytes (for example, by MSI level or chemical class) |
| Molecule Name | Analyte name. Do not include the adduct in the name so that multiple adducts of the same compound remain grouped |
| Molecule Formula | Neutral molecular formula. Used by Skyline to calculate precursor *m/z* |
| Precursor adduct | Precursor ion type (for example, `[M+H]` or `[M+Na]`). Used with formula and charge to calculate *m/z* |
| Precursor charge | Charge state of the precursor. Used with formula and adduct to calculate *m/z* |
| Explicit Retention Time | Expected retention time (recommended) |
| InChIKey | Unique structural identifier for linking to external metadata |
| SMILES | Structural representation. Also used to group the same compound that may appear under different names |

After the list is complete:

1. Copy the cells (including headers) from Excel.
2. Paste them into the empty **Targets** pane in Skyline.
3. Verify that Skyline has mapped the columns correctly, then click **OK**.
4. When the Auto-select dialog appears, click **Enable**.

Enabling Auto-select applies the document Transition Settings (including the 10-peak isotope configuration) and finishes addition of the transitions and isotopologues.

### Report Columns

A Live Report (or Document Grid report) is configured to export the following columns. These columns are consumed by the post-acquisition processing scripts described in Section 5.

| Skyline Column Name | Column Description | Used For |
|---------------------|--------------------|----------|
| Molecule List Name | Grouping name assigned in the transition list | Identifies the source list; used with `molecule_lists.tsv` to control best-precursor selection and MSI level |
| Molecule Name | Name of the analyte | Primary identifier; part of the unique feature key |
| Precursor | Precursor ion description (*m/z* + adduct) | Part of the unique feature key. Different precursors of the same molecule are retained as separate rows unless best-precursor selection is enabled for that list |
| Precursor Adduct | Precursor ion type (for example, `[M+H]`) | Exported as `Precursor adduct` in the summary workbooks |
| Precursor Mz | Calculated precursor *m/z* | Exported as `Precursor m/z` |
| SMILES | Structure string | Part of the unique feature key; used to group the same compound |
| Replicate | Sample / injection name | Matched to `samples.tsv` to determine batch, sample type, and sample group |
| Area | Integrated chromatographic peak area | Primary quantitative value. Used for blank-maximum calculation, the blank filter, blank subtraction, and selection of the highest-area replicate |
| Height | Chromatographic peak height | Quality filter (must meet `min_peak_height`). Also used for blank-maximum calculation and blank subtraction |
| Mass Error PPM | Mass error of the detected peak in parts per million | Quality filter (retained only if within ±`mass_error_ppm`). Exported for review |
| Isotope Dot Product | Similarity score (0–1) between the observed isotope distribution and the theoretical distribution | Quality filter: a row is retained if the value is missing (NaN) or ≥ `minimum_isotope_dot_product` |
| Isotope Dist Rank | Rank of this isotopologue by theoretical natural-abundance intensity (1 = most abundant isotopologue) | Quality filter: only rank 1 is retained |
| Average Measured Retention Time | Average observed retention time of the peak across replicates | Exported as `Average RT` and averaged across batches in the combined report |
| Retention Time | Observed retention time of the peak | Exported for review (no filtering or correction is applied) |

---

## 3. Skyline Quantitative Analysis: PFAS Analytes

PFAS analytes are quantified in the negative-mode template (`MOHD_Exposomics_Neg_w-PFAS-Quant.sky`) using labeled internal standards and multi-point calibration curves. The same document also contains Level 2 IDs and other suspected analytes, which are integrated as described in Section 4. The Skyline document configuration described in Section 2 applies.

### Molecule Settings (Quantification)

The PFAS template uses the following quantification settings under Molecule Settings → Quantification:

| Setting | Value |
|---------|-------|
| Regression fit | Linear |
| Normalization method | Ratio to Heavy |
| Simple precursor ratios | Off |
| Regression weighting | 1 / x |
| MS level | 1 |
| Units | ng/mL |
| Calculate LOD by | None |

### Data Import and Calibration Curve Setup

For each analytical batch, create a separate folder and copy the MOHD_Exposomics_Neg_w-PFAS-Quant.sky template into it. Open the template in Skyline and import all acquisition files from the corresponding batch without changing their filenames.

In the Replicate report, enter the concentrations of the calibration standards as shown below. Assign the sample type as Blank for Cal 0, Standard for Cal 1–14, and Unknown for all other samples. The internal standard (IS) concentration is 1 ng/mL.

| Standard | Concentration (ng/mL) |
|----------|-----------------------|
| Cal 0 | 0 |
| Cal 1 | 0.00005 |
| Cal 2 | 0.0001 |
| Cal 3 | 0.0005 |
| Cal 4 | 0.001 |
| Cal 5 | 0.005 |
| Cal 6 | 0.01 |
| Cal 7 | 0.05 |
| Cal 8 | 0.1 |
| Cal 9 | 0.5 |
| Cal 10 | 1 |
| Cal 11 | 5 |
| Cal 12 | 10 |
| Cal 13 | 50 |
| Cal 14 | 100 |

The internal standard or surrogate assigned to each PFAS is listed below. These assignments can also be verified in the Molecule Quantification report, along with the concentration multiplier.

| Compound | IS / Surrogate |
|----------|----------------|
| PFBA | PFBA-IS |
| PFPeA | PFPeA-IS |
| PFHxA | PFHxA-IS |
| PFHpA | PFHpA-IS |
| PFOA | PFOA-IS |
| PFNA | PFNA-IS |
| PFDA | PFDA-IS |
| PFUA | PFUA-IS |
| PFDoA | PFDoA-IS |
| PFTeDA | None |
| PFBS | PFBS-IS |
| PFHxS | PFHxS-IS |
| PFOS | PFOS-IS |
| 4:2 FTS | 4:2 FTS-IS |
| 6:2 FTS | 6:2 FTS-IS |
| 8:2 FTS | 8:2 FTS-IS |
| PFOSA | PFOSA-IS |
| N-MeFOSAA | N-MeFOSAA-IS |
| N-EtFOSAA | N-EtFOSAA-IS |
| PFTrDA | PFNA-IS |
| PFPeS | PFPeA-IS |
| PFHpS | PFHpA-IS |
| PFNS | PFDA-IS |
| PFDS | PFDA-IS |
| PFDoDS | PFDoA-IS |
| N-MeFOSA | PFNA-IS |
| N-EtFOSA | None |
| N-MeFOSE | None |
| N-EtFOSE | N-EtFOSAA-IS |
| HFPO-DA (GenX) | PFHxA-IS |
| DONA | PFOA-IS |
| PFMPA | PFBA-IS |
| PFMBA | PFPeA-IS |
| PFDHA | PFPeA-IS |
| 9Cl-PF3ONS | PFOA-IS |
| 11Cl-PF3OUdS | PFDA-IS |
| PFEESA | PFBS-IS |
| 3:3 FTCA | PFHxA-IS |
| 5:3 FTCA | PFOA-IS |
| 7:3 FTCA | PFOA-IS |

### Peak Integration

Enable the Synchronize Integration option and manually integrate the PFAS peaks. Check the peak boundaries across all injections and adjust them as needed. When multiple peaks are present, refer to a previously reviewed batch to identify the appropriate peak. Review the calibration curve R² and exclude calibration points as needed to establish an appropriate concentration range. Save the completed Skyline document in the batch folder.

### Concentration Calculation and Data Export

Import the MOHD_Molecule_Conc_Area_ppm_acq-time.skyr report template into Skyline and review the calculated PFAS concentrations for each sample. Recheck the calculated concentrations of the calibration standards and exclude calibration points as needed. Finally, export the MOHD_Molecule_Conc_Area_ppm_acq-time report.

### Final Data Matrix

Generate the final data matrix using the calculated PFAS concentrations from the exported report. Label concentrations below the LOQ for each PFAS as <LOQ and export the PFAS concentrations for all samples.

### Quality Assessment

For quality assessment, review the PFAS concentrations in the external QC samples included in each batch. In particular, compare the measured PFAS concentrations in the NIST sample included in the last batch of each lot with the known values provided by NIST.

| Compound | NIST Concentration (ng/mL)* |
|----------|-----------------------------|
| PFOA | 3.27 ± 0.06 |
| PFNA | 0.72 ± 0.028 |
| PFDA | 0.322 ± 0.007 |
| PFUnA | 0.186 ± 0.003 |
| PFHxS | 3.25 ± 0.08 |
| PFOS | 10.64 ± 0.13 |

*The concentrations provided by NIST are not certified reference values. Reference: National Institute of Standards and Technology (NIST). Certificate of Analysis: Standard Reference Material 1950—Metabolites in Frozen Human Plasma. October 12, 2023. Table A7, p. 10. https://tsapps.nist.gov/srmext/certificates/1950.pdf

---

## 4. Skyline Qualitative Screening: Suspected Analytes and Lvl-2 IDs

Suspected exposure analytes and MS-DIAL-identified unknowns are analyzed in a separate Skyline document acquired in positive mode. (PFAS quantification is performed in negative mode; see Section 3.) Two categories of targets are included in the positive-mode document:

**Suspected analytes with authentic standards (Level 1).** Transition lists are built from authentic chemical standards that have been run on the same instrument and method. Retention time and mass accuracy are confirmed against the standard injections. Manual integration is performed where automated peak picking is unreliable.

**MS-DIAL-identified unknowns (Level 2).** Features that were putatively identified by spectral library matching in MS-DIAL (Section 1) are imported as additional transition lists. These targets lack authentic standards in the current study and are reported at MSI Level 2. Because no standard mixture contains these analytes, the highest-area sample is used as the reference for precursor selection during post-acquisition processing.

Both categories use the Transition Settings, transition list format, and report columns described in Section 2. After manual review and integration, quantitative results are exported as tab-separated files for automated processing.

---

## 5. Automated Post-Acquisition Processing

After Skyline export, two Python scripts apply quality filters, blank correction, and multi-batch integration. The first script processes each batch independently and writes a per-batch Excel summary. The second script reads those summaries and produces a single combined workbook.

### Directory Organization

Place all configuration files and scripts in a single working directory. Paths in `input_parameters.tsv` may be absolute or relative to the working directory. The scripts use `pathlib` so the same files work on Windows, macOS, and Linux.

```
working_directory/
├── input_parameters.tsv
├── batches.tsv
├── samples.tsv
├── molecule_lists.tsv
├── heuristic_rules.tsv          (optional)
├── process_skyline_batches.py
├── combine_summary_results.py
├── skyline_results/             (input_dir)
│   ├── B1_Pos_Quant.tsv
│   ├── B2_Pos_Quant.tsv
│   └── ...
└── batch_summary_results/       (output_dir)
    ├── B1_results_summary.xlsx
    ├── B2_results_summary.xlsx
    └── Combined_Report.xlsx
```

### Input Files

#### `input_parameters.tsv`

Two-column tab-separated file (`parameter` and `value`). Controls file locations and quality thresholds used by both scripts.

| Parameter | Description | Example |
|-----------|-------------|---------|
| `input_dir` | Directory containing the Skyline TSV exports listed in `batches.tsv` | `./skyline_results` |
| `output_dir` | Directory where per-batch Excel summaries and the combined report are written. The combine script reads from and writes to this directory | `./batch_summary_results` |
| `minimum_isotope_dot_product` | Minimum acceptable Isotope Dot Product. Rows with a non-missing value below this threshold are discarded. Missing values are retained | `0.8` |
| `mass_error_ppm` | Absolute mass error limit. Rows with Mass Error PPM outside ±this value are discarded | `10.0` |
| `min_peak_height` | Minimum peak height. Rows below this value are discarded | `5000` |
| `blank_factor` | Multiplier applied to the maximum blank Area. A measurement is retained only if its Area exceeds `blank_factor` × Blank_Max_Area | `10` |
| `pick_best_precursor` | Global default for best-precursor selection. Overridden per list by the `pick_best_precursor` column in `molecule_lists.tsv` | `TRUE` |
| `combined_output_file` | Filename of the multi-batch combined workbook | `Combined_Report.xlsx` |

#### `batches.tsv`

Lists the Skyline result files to process. One row per batch.

| Column | Description |
|--------|-------------|
| `batch_name` | Short identifier used for the output filename and for matching samples (`B1`, `B2`, …) |
| `skyline_results_file` | Filename of the Skyline TSV export. The file is expected inside `input_dir` |

#### `samples.tsv`

Describes every sample (replicate) that should appear in the output. Samples not listed, or listed with `use_sample` = false, are excluded. The scripts accept either `sample_name` or `replicate` as the sample identifier column. Values in `sample_type` and `use_sample` are normalized to lowercase.

| Column | Description | Allowed values |
|--------|-------------|----------------|
| `sample_name` or `replicate` | Exact sample name as it appears in the Skyline Replicate column | — |
| `batch_name` | Batch the sample belongs to. Must match a `batch_name` in `batches.tsv` | — |
| `sample_type` | Role of the sample. Used to identify blanks and QC samples and to restrict the Final Report | `standard`, `qc`, `study_sample`, `blank`, `double_blank`, `other` |
| `sample_group` | Optional grouping label written above the sample columns in the Excel output (for example, `QC`, `Blank`, `CCH`) | Free text |
| `use_sample` | Whether the sample is included in the output | `true` / `false` |

#### `molecule_lists.tsv`

Controls best-precursor selection and records MSI level for each Molecule List Name.

| Column | Description |
|--------|-------------|
| `molecule_list_name` | Exact Molecule List Name from Skyline |
| `pick_best_precursor` | If `TRUE`, only the precursor with the highest Area in the highest-area sample is retained for each molecule in this list. If `FALSE`, all precursors are kept |
| `MSI Level` | Optional annotation (for example, 1 or 2) written into the output for reference |

#### `heuristic_rules.tsv` (optional)

Post-processing rules applied by the combine script. Used to drop known false positives or to keep only a preferred precursor and optionally normalize names or SMILES.

| Column | Description |
|--------|-------------|
| `rule_id` | Unique identifier |
| `rule_type` | `drop` or `keep_precursor` |
| `match_molecule_name` | Molecule Name to match (required) |
| `match_list_name` | Optional Molecule List Name filter |
| `match_precursor` | Precursor to keep (required for `keep_precursor`) |
| `new_molecule_name` | Optional replacement name |
| `new_smiles` | Optional replacement SMILES |
| `notes` | Free-text description |

### Per-Batch Processing (`process_skyline_batches.py`)

Run from the working directory:

```bash
python process_skyline_batches.py
```

The script reads the configuration files, loads every Skyline TSV listed in `batches.tsv`, and writes one Excel workbook per batch into `output_dir`.

#### Load and Attach Metadata

Each Skyline TSV is read and tagged with its `batch_name`. The combined table is then left-joined to `samples.tsv` on sample name and batch so that every row receives `sample_type`, `sample_group`, and `use_sample`. Rows whose sample is not marked for use are discarded.

#### Quality Filters

Rows that fail any of the following criteria are discarded:

- `Isotope Dot Product` is missing (NaN) **or** ≥ `minimum_isotope_dot_product`
- `Isotope Dist Rank` = 1
- `Height` ≥ `min_peak_height`
- `Mass Error PPM` is within ±`mass_error_ppm`

#### Best-Precursor Selection

For each Molecule List Name whose `pick_best_precursor` flag is true, the script identifies the sample with the highest Area for each molecule and retains only the precursor that produced that maximum. All other precursors of the same molecule are removed. Lists with the flag set to false keep every precursor. For Level 1 lists this is typically the standard mixture; for Level 2 (MS-DIAL) lists the highest-area study sample is used as the reference.

#### Blank Identification and Statistics

Samples whose `sample_type` is `blank` or `double_blank` are treated as blanks for their batch. Blanks are grouped by the unique combination of **Molecule Name + Precursor + SMILES** within each batch. For each group the maximum Area and maximum Height observed in any blank are recorded. Features that are never observed in a blank receive a blank maximum of zero.

#### Blank Filtering and Subtraction

A measurement is retained only if:

```
Area > blank_factor × Blank_Max_Area
```

- Rows that fail this test are set to NaN in all blank-filtered and blank-corrected columns.
- Rows that pass receive:
  - Blank-filtered Area / Height = original value
  - Blank-corrected Area / Height = original value − the corresponding blank maximum

#### Highest-Area Reference

For each unique combination of Molecule Name + Precursor + SMILES, the replicate that produced the single highest Area is recorded as `Highest_Area_Replicate`, together with its Area value.

#### Per-Batch Output Sheets

The script writes one Excel workbook per batch (`{batch}_results_summary.xlsx`). Each workbook contains wide-format pivots (one column per replicate). Metadata columns appear on the left; sample columns appear to the right. Two annotation rows sit above the sample names:

- **Sample Group** — the value from `samples.tsv`
- **Sample Type** — the value from `samples.tsv`

| Sheet | Contents |
|-------|----------|
| Area | Integrated peak Area for every retained feature and sample |
| Height | Peak Height for every retained feature and sample |
| Retention_Time | Observed Retention Time |
| Mass_Error_PPM | Mass Error in ppm. Cells are color-scaled by absolute value (lighter red near 0, darker red toward ±15 ppm) |
| Area_BlankFiltered | Area after applying the blank filter. Values that failed the filter are blank |
| Height_BlankFiltered | Height after applying the blank filter |
| Area_BlankCorrected | Area after blank subtraction (original − blank maximum) for features that passed the filter |
| Height_BlankCorrected | Height after blank subtraction for features that passed the filter |
| Blank_Statistics | Per-feature blank summary: Blank_Max_Area, Blank_Max_Height, followed by the individual blank Area and Height columns |
| QC_Statistics | Per-feature QC summary: QC_Median_Area, QC_CV_Area, QC_Median_Height, QC_CV_Height, followed by the individual QC Area and Height columns |

Area and Height sheets use a per-molecule color scale (blue = low, white = mid, red = high) so that intensity is judged relative to the range observed for that analyte.

### Multi-Batch Integration (`combine_summary_results.py`)

Run after the per-batch script:

```bash
python combine_summary_results.py
```

The script reads every `{batch}_results_summary.xlsx` from `output_dir` and writes a single `Combined_Report.xlsx` into the same directory.

#### Merge Keys

Sheets are outer-merged on:

**Molecule List Name + Molecule Name + Precursor + Precursor adduct + Precursor m/z + SMILES**

Average RT is **not** part of the merge key. After the merge, the per-batch Average RT values are averaged into a single `Average RT` column that appears after Precursor m/z.

#### Heuristic Rules

If `heuristic_rules.tsv` is present, the rules are applied after the merge. `drop` rules remove matching rows. `keep_precursor` rules retain only the specified precursor for a molecule and optionally update the name or SMILES.

#### Combined Workbook Sheets

| Sheet | Contents |
|-------|----------|
| Area_Combined | Wide Area table across all batches. Sample columns are ordered by batch then sample name. Sample Group and Sample Type annotation rows are present |
| Height_Combined | Wide Height table across all batches |
| Retention_Time_Combined | Wide Retention Time table |
| Mass_Error_PPM_Combined | Wide Mass Error table with absolute-value color scaling |
| Area_BlankFiltered_Combined | Wide blank-filtered Area table |
| Height_BlankFiltered_Combined | Wide blank-filtered Height table |
| Area_BlankCorrected_Combined | Wide blank-corrected Area table |
| Height_BlankCorrected_Combined | Wide blank-corrected Height table |
| Blank_Statistics | Blank summary statistics from every batch, grouped by statistic type (all Blank_Max_Area columns together, then all Blank_Max_Height columns, then individual blank Area columns, then individual blank Height columns) |
| QC_Statistics | QC summary statistics from every batch, grouped the same way (all QC_Median_Area columns together, then QC_CV_Area, QC_Median_Height, QC_CV_Height, then individual QC Area and Height columns) |
| Final_Report | Blank-corrected Area restricted to `study_sample` columns only. Includes a `# Detections` count and drops features with zero detections across all study samples |

All combined sheets include the metadata columns Molecule List Name, Molecule Name, Precursor, Precursor adduct, Precursor m/z, Average RT, and SMILES. Sample Group and Sample Type annotation rows appear above the sample columns on every data and statistics sheet.
