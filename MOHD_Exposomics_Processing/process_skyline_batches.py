import numpy as np
import pandas as pd
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.utils import get_column_letter

# ============================================================
# Load configuration
# ============================================================
def load_parameters(path):
    df = pd.read_csv(path, sep='\t')
    params = dict(zip(df['parameter'], df['value']))
    for key in ['minimum_isotope_dot_product', 'mass_error_ppm', 'min_peak_height', 'blank_factor']:
        if key in params:
            params[key] = float(params[key])
    params['pick_best_precursor'] = str(params.get('pick_best_precursor', 'TRUE')).upper() == 'TRUE'
    return params

params = load_parameters('input_parameters.tsv')

# Platform-agnostic defaults
input_dir = Path(params.get('input_dir', './skyline_results'))
output_dir = Path(params.get('output_dir', './batch_summary_results'))
output_dir.mkdir(parents=True, exist_ok=True)

batches = pd.read_csv('batches.tsv', sep='\t')
samples = pd.read_csv('samples.tsv', sep='\t')
molecule_lists = pd.read_csv('molecule_lists.tsv', sep='\t')

# Accept either sample_name or replicate as the sample identifier column
if 'sample_name' in samples.columns and 'replicate' not in samples.columns:
    samples = samples.rename(columns={'sample_name': 'replicate'})
elif 'sample_name' in samples.columns and 'replicate' in samples.columns:
    samples = samples.drop(columns=['sample_name'])

# Normalize sample_type and use_sample to lowercase
samples['sample_type'] = samples['sample_type'].astype(str).str.strip().str.lower()
samples['use_sample'] = samples['use_sample'].astype(str).str.strip().str.lower() == 'true'
molecule_lists['pick_best_precursor'] = molecule_lists['pick_best_precursor'].astype(str).str.upper() == 'TRUE'

print(f"Loaded parameters from input_parameters.tsv")
print(f"Input directory: {input_dir.resolve()}")
print(f"Output directory: {output_dir.resolve()}")
print(f"Batches defined: {len(batches)}")
print(f"Samples defined: {len(samples)}")
print(f"Molecule lists defined: {len(molecule_lists)}")

# ============================================================
# Load all Skyline results and attach metadata
# ============================================================
all_data = []
for _, row in batches.iterrows():
    batch_name = row['batch_name']
    tsv_path = Path(row['skyline_results_file'])
    if not tsv_path.is_absolute():
        tsv_path = input_dir / tsv_path
    print(f"Loading {batch_name}: {tsv_path}")
    df = pd.read_csv(tsv_path, sep='\t')
    df['batch_name'] = batch_name
    all_data.append(df)

combined = pd.concat(all_data, ignore_index=True)
print(f"Total rows loaded: {len(combined)}")

# Merge sample metadata
combined = combined.merge(
    samples[['replicate', 'batch_name', 'sample_type', 'sample_group', 'use_sample']],
    left_on=['Replicate', 'batch_name'],
    right_on=['replicate', 'batch_name'],
    how='left'
)

# Drop samples not marked for use
combined = combined[combined['use_sample'] == True].copy()
print(f"Rows after excluding unused samples: {len(combined)}")

# ============================================================
# Quality filters
# ============================================================
min_idp = params['minimum_isotope_dot_product']
mass_err = params['mass_error_ppm']
min_height = params['min_peak_height']

# Isotope Dot Product: keep if >= threshold or NaN
idp_ok = (combined['Isotope Dot Product'] >= min_idp) | combined['Isotope Dot Product'].isna()
combined = combined[idp_ok].copy()

# Isotope Dist Rank == 1
combined = combined[combined['Isotope Dist Rank'] == 1].copy()

# Mass error window
combined = combined[
    (combined['Mass Error PPM'].abs() <= mass_err) |
    combined['Mass Error PPM'].isna()
].copy()

# Minimum peak height
combined = combined[combined['Height'] >= min_height].copy()

print(f"Rows after quality filters: {len(combined)}")

# ============================================================
# Best precursor selection (global, using standard samples)
# ============================================================
def select_best_precursor(df, molecule_lists_df, default_pick):
    pick_map = dict(zip(molecule_lists_df['molecule_list_name'],
                        molecule_lists_df['pick_best_precursor']))

    results = []
    for mol_list, group in df.groupby('Molecule List Name', dropna=False):
        do_pick = pick_map.get(mol_list, default_pick)
        if not do_pick:
            results.append(group)
            continue

        standards = group[group['sample_type'] == 'standard']
        if len(standards) == 0:
            results.append(group)
            continue

        best = (standards
                .groupby(['Molecule Name', 'Precursor'])['Area']
                .max()
                .reset_index()
                .sort_values('Area', ascending=False)
                .drop_duplicates(subset=['Molecule Name'])
                [['Molecule Name', 'Precursor']])

        kept = group.merge(best, on=['Molecule Name', 'Precursor'], how='inner')
        results.append(kept)

    return pd.concat(results, ignore_index=True) if results else df

combined = select_best_precursor(combined, molecule_lists, params['pick_best_precursor'])
print(f"Rows after best-precursor selection: {len(combined)}")

# ============================================================
# Per-batch blank statistics and correction
# ============================================================
blank_factor = params['blank_factor']

def process_batch(batch_df, batch_name):
    blanks = batch_df[batch_df['sample_type'].isin(['blank', 'double_blank'])]
    blank_stats = (blanks
                   .groupby(['Molecule Name', 'Precursor', 'SMILES'])
                   .agg(Blank_Max_Area=('Area', 'max'),
                        Blank_Max_Height=('Height', 'max'))
                   .reset_index())

    batch_df = batch_df.merge(blank_stats, on=['Molecule Name', 'Precursor', 'SMILES'], how='left')
    batch_df['Blank_Max_Area'] = batch_df['Blank_Max_Area'].fillna(0)
    batch_df['Blank_Max_Height'] = batch_df['Blank_Max_Height'].fillna(0)

    batch_df['Passes_Blank_Filter'] = batch_df['Area'] > (blank_factor * batch_df['Blank_Max_Area'])
    batch_df['Area_BlankSubtracted'] = np.where(
        batch_df['Passes_Blank_Filter'],
        batch_df['Area'] - batch_df['Blank_Max_Area'],
        np.nan
    )
    batch_df['Height_BlankSubtracted'] = np.where(
        batch_df['Passes_Blank_Filter'],
        batch_df['Height'] - batch_df['Blank_Max_Height'],
        np.nan
    )

    # Normalize metadata column names for output
    if 'Precursor Adduct' in batch_df.columns:
        batch_df['Precursor adduct'] = batch_df['Precursor Adduct']
    if 'Precursor Mz' in batch_df.columns:
        batch_df['Precursor m/z'] = batch_df['Precursor Mz']
    if 'Average Measured Retention Time' in batch_df.columns:
        batch_df['Average RT'] = batch_df['Average Measured Retention Time']
    return batch_df

# ============================================================
# Excel writing helpers
# ============================================================
header_font = Font(bold=True, color="FFFFFF")
header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
thin_border = Border(
    left=Side(style='thin', color='CCCCCC'),
    right=Side(style='thin', color='CCCCCC'),
    top=Side(style='thin', color='CCCCCC'),
    bottom=Side(style='thin', color='CCCCCC')
)

def write_sheet(wb, pivot_df, sample_meta, sheet_name, title, color_scale=True):
    ws = wb.create_sheet(title=sheet_name)
    ws['A1'] = title
    ws['A1'].font = Font(bold=True, size=14, color="1F4E79")

    meta_cols = [c for c in pivot_df.columns if c not in sample_meta['replicate'].values]
    n_meta = len(meta_cols)

    ws.cell(row=2, column=n_meta, value="Sample Group")
    ws.cell(row=3, column=n_meta, value="Sample Type")

    sample_cols = [c for c in pivot_df.columns if c in sample_meta['replicate'].values]
    for i, col in enumerate(sample_cols, start=n_meta + 1):
        meta = sample_meta[sample_meta['replicate'] == col].iloc[0]
        ws.cell(row=2, column=i, value=meta['sample_group'])
        ws.cell(row=3, column=i, value=meta['sample_type'])

    for r_idx, row in enumerate(dataframe_to_rows(pivot_df, index=False, header=True), start=4):
        for c_idx, value in enumerate(row, start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=value)
            if r_idx == 4:
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = Alignment(horizontal='center')
            cell.border = thin_border

    for col in range(1, len(pivot_df.columns) + 1):
        ws.column_dimensions[get_column_letter(col)].width = 14 if col > n_meta else 28
    ws.freeze_panes = f"{get_column_letter(n_meta + 1)}5"

    if color_scale and len(sample_cols) > 0:
        last_col = get_column_letter(len(pivot_df.columns))
        for row_idx in range(5, ws.max_row + 1):
            rule = ColorScaleRule(
                start_type='min', start_color='BDD7EE',
                mid_type='percentile', mid_value=50, mid_color='FFFFFF',
                end_type='max', end_color='F4B183'
            )
            ws.conditional_formatting.add(
                f"{get_column_letter(n_meta + 1)}{row_idx}:{last_col}{row_idx}", rule
            )

    return ws

def make_pivot(df, value_col, sample_meta):
    id_cols = ['Molecule List Name', 'Molecule Name', 'Precursor', 'Precursor adduct', 'Precursor m/z', 'Average RT', 'SMILES']
    highest = (df.sort_values('Area', ascending=False)
               .drop_duplicates(subset=['Molecule Name', 'Precursor'])
               [['Molecule Name', 'Precursor', 'Replicate', 'Area']]
               .rename(columns={'Replicate': 'Highest_Area_Replicate',
                                'Area': 'Highest_Area_Replicate_Area'}))

    pivot = df.pivot_table(
        index=id_cols,
        columns='Replicate',
        values=value_col,
        aggfunc='first'
    ).reset_index()

    pivot = pivot.merge(highest, on=['Molecule Name', 'Precursor'], how='left')

    sample_order = sample_meta['replicate'].tolist()
    sample_cols = [c for c in sample_order if c in pivot.columns]
    other_cols = [c for c in pivot.columns if c not in sample_cols and c not in id_cols]
    pivot = pivot[id_cols + other_cols + sample_cols]
    return pivot

# ============================================================
# Process and write each batch
# ============================================================
for _, batch_row in batches.iterrows():
    batch_name = batch_row['batch_name']
    print(f"Processing batch: {batch_name}")

    batch_df = combined[combined['batch_name'] == batch_name].copy()
    if len(batch_df) == 0:
        print(f"  No data for {batch_name}, skipping")
        continue

    batch_df = process_batch(batch_df, batch_name)

    batch_samples = samples[
        (samples['batch_name'] == batch_name) &
        (samples['use_sample'] == True)
    ].copy()

    pivot_area = make_pivot(batch_df, 'Area', batch_samples)
    pivot_height = make_pivot(batch_df, 'Height', batch_samples)
    pivot_rt = make_pivot(batch_df, 'Retention Time', batch_samples)
    pivot_mass = make_pivot(batch_df, 'Mass Error PPM', batch_samples)
    pivot_area_filt = make_pivot(batch_df, 'Area_BlankSubtracted', batch_samples)
    pivot_height_filt = make_pivot(batch_df, 'Height_BlankSubtracted', batch_samples)

    wb = Workbook()
    wb.remove(wb.active)

    write_sheet(wb, pivot_area, batch_samples, "Area", "Area", color_scale=True)
    write_sheet(wb, pivot_height, batch_samples, "Height", "Height", color_scale=True)
    write_sheet(wb, pivot_rt, batch_samples, "Retention_Time", "Retention Time", color_scale=False)
    write_sheet(wb, pivot_mass, batch_samples, "Mass_Error_PPM", "Mass Error PPM", color_scale=False)
    write_sheet(wb, pivot_area_filt, batch_samples, "Area_BlankFiltered",
                f"Area - Blank Filtered ({blank_factor}X)", color_scale=True)
    write_sheet(wb, pivot_height_filt, batch_samples, "Height_BlankFiltered",
                f"Height - Blank Filtered ({blank_factor}X)", color_scale=True)

    # Blank-corrected pivots (subtract blank max only where filter passes)
    pivot_area_corr = make_pivot(batch_df, 'Area_BlankSubtracted', batch_samples)
    pivot_height_corr = make_pivot(batch_df, 'Height_BlankSubtracted', batch_samples)
    write_sheet(wb, pivot_area_corr, batch_samples, "Area_BlankCorrected",
                f"Area after Blank Subtraction ({blank_factor}X)", color_scale=True)
    write_sheet(wb, pivot_height_corr, batch_samples, "Height_BlankCorrected",
                f"Height after Blank Subtraction ({blank_factor}X)", color_scale=True)

    # ---- Helper to write a stats sheet with annotation rows and grouped columns ----
    def write_stats_sheet(wb, stats_df, sample_list, sheet_title, sheet_name, key_cols_list):
        if stats_df is None or stats_df.empty:
            return
        # Reorder: key cols, summary stats, all Area cols, all Height cols
        summary_cols = [c for c in stats_df.columns if c not in key_cols_list
                         and not str(c).endswith("_Area") and not str(c).endswith("_Height")]
        area_cols = sorted([c for c in stats_df.columns if str(c).endswith("_Area")])
        height_cols = sorted([c for c in stats_df.columns if str(c).endswith("_Height")])
        ordered = [c for c in key_cols_list if c in stats_df.columns] + summary_cols + area_cols + height_cols
        stats_df = stats_df[ordered]

        ws = wb.create_sheet(title=sheet_name)
        ws['A1'] = sheet_title
        ws['A1'].font = Font(bold=True, size=14, color="1F4E79")
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max(1, len(stats_df.columns)))

        # Annotation rows (Sample Group / Sample Type) for individual sample columns
        sample_lookup = batch_samples.set_index("replicate")[["sample_type", "sample_group"]].to_dict("index")
        first_sample_col = len(key_cols_list) + len(summary_cols) + 1  # 1-based

        if first_sample_col > 1:
            ws.cell(row=2, column=first_sample_col - 1, value="Sample Group").font = Font(bold=True, italic=True)
            ws.cell(row=3, column=first_sample_col - 1, value="Sample Type").font = Font(bold=True, italic=True)

        # Headers at row 4
        for c_idx, col_name in enumerate(stats_df.columns, start=1):
            cell = ws.cell(row=4, column=c_idx, value=col_name)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", wrap_text=True)
            cell.border = thin_border

            # Annotation for individual sample columns
            base_name = str(col_name).replace("_Area", "").replace("_Height", "")
            if c_idx >= first_sample_col and base_name in sample_lookup:
                info = sample_lookup[base_name]
                gcell = ws.cell(row=2, column=c_idx, value=info.get("sample_group", ""))
                tcell = ws.cell(row=3, column=c_idx, value=info.get("sample_type", ""))
                for c in (gcell, tcell):
                    c.font = Font(italic=True, size=9)
                    c.alignment = Alignment(horizontal="center")
                    c.border = thin_border

        # Data starting at row 5
        for r_idx, row in enumerate(dataframe_to_rows(stats_df, index=False, header=False), start=5):
            for c_idx, value in enumerate(row, start=1):
                cell = ws.cell(row=r_idx, column=c_idx, value=value)
                cell.border = thin_border

        for col in range(1, len(stats_df.columns) + 1):
            ws.column_dimensions[get_column_letter(col)].width = 18
        ws.freeze_panes = 'E5'

    # ---- Blank Statistics ----
    blank_samples = batch_samples[batch_samples["sample_type"].isin(["blank", "double_blank"])]["replicate"].tolist()
    blank_summary = (batch_df[['Molecule List Name', 'Molecule Name', 'Precursor',
                               'Precursor adduct', 'Precursor m/z', 'Average RT', 'SMILES',
                               'Blank_Max_Area', 'Blank_Max_Height']]
                     .drop_duplicates())
    if blank_samples:
        blank_area = (batch_df[batch_df["Replicate"].isin(blank_samples)]
                      .pivot_table(index=["Molecule List Name", "Molecule Name", "Precursor", "Precursor adduct", "Precursor m/z", "Average RT", "SMILES"],
                                   columns="Replicate", values="Area", aggfunc="first")
                      .add_suffix("_Area")
                      .reset_index())
        blank_height = (batch_df[batch_df["Replicate"].isin(blank_samples)]
                        .pivot_table(index=["Molecule List Name", "Molecule Name", "Precursor", "Precursor adduct", "Precursor m/z", "Average RT", "SMILES"],
                                     columns="Replicate", values="Height", aggfunc="first")
                        .add_suffix("_Height")
                        .reset_index())
        blank_stats_df = (blank_summary
                          .merge(blank_area, on=["Molecule List Name", "Molecule Name", "Precursor", "Precursor adduct", "Precursor m/z", "Average RT", "SMILES"], how="left")
                          .merge(blank_height, on=["Molecule List Name", "Molecule Name", "Precursor", "Precursor adduct", "Precursor m/z", "Average RT", "SMILES"], how="left"))
    else:
        blank_stats_df = blank_summary
    blank_stats_df = blank_stats_df.sort_values(["Molecule List Name", "Molecule Name"])
    write_stats_sheet(
        wb, blank_stats_df, blank_samples,
        f"Blank Max Area/Height + individual blank samples (used for {blank_factor}X filter)",
        "Blank_Statistics",
        ["Molecule List Name", "Molecule Name", "Precursor", "Precursor adduct", "Precursor m/z", "Average RT", "SMILES"]
    )

    # ---- QC Statistics ----
    qc_samples = batch_samples[batch_samples["sample_type"] == "qc"]["replicate"].tolist()
    qc_stats_rows = []
    if qc_samples:
        for (mol_list, mol_name, prec, adduct, mz, avg_rt, smiles), grp in batch_df.groupby(
                ["Molecule List Name", "Molecule Name", "Precursor", "Precursor adduct", "Precursor m/z", "Average RT", "SMILES"]):
            qc_grp = grp[grp["Replicate"].isin(qc_samples)]
            if len(qc_grp) == 0:
                continue
            area_med = qc_grp["Area"].median()
            height_med = qc_grp["Height"].median()
            area_cv = (qc_grp["Area"].std() / area_med * 100) if area_med and area_med > 0 else None
            height_cv = (qc_grp["Height"].std() / height_med * 100) if height_med and height_med > 0 else None
            row_dict = {
                "Molecule List Name": mol_list,
                "Molecule Name": mol_name,
                "Precursor": prec,
                "Precursor adduct": adduct,
                "Precursor m/z": mz,
                "Average RT": avg_rt,
                "SMILES": smiles,
                "QC_Median_Area": area_med,
                "QC_Median_Height": height_med,
                "QC_CV_Area": area_cv,
                "QC_CV_Height": height_cv,
            }
            for samp in sorted(qc_samples):
                a_val = qc_grp.loc[qc_grp["Replicate"] == samp, "Area"]
                h_val = qc_grp.loc[qc_grp["Replicate"] == samp, "Height"]
                row_dict[f"{samp}_Area"] = a_val.iloc[0] if len(a_val) else None
                row_dict[f"{samp}_Height"] = h_val.iloc[0] if len(h_val) else None
            qc_stats_rows.append(row_dict)
    qc_stats_df = pd.DataFrame(qc_stats_rows)
    write_stats_sheet(
        wb, qc_stats_df, qc_samples,
        "QC Statistics (median, %CV, and individual QC samples)",
        "QC_Statistics",
        ["Molecule List Name", "Molecule Name", "Precursor", "Precursor adduct", "Precursor m/z", "Average RT", "SMILES"]
    )

    out_path = output_dir / f"{batch_name}_results_summary.xlsx"
    wb.save(out_path)
    print(f"  Wrote {out_path}")

print("Processing complete.")
