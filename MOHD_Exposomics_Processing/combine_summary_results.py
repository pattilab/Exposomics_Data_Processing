#!/usr/bin/env python3
"""
Combine per-batch summary Excel files into a single wide report.

Reads configuration from TSV files in the working directory:
  - input_parameters.tsv
  - batches.tsv
  - samples.tsv
  - heuristic_rules.tsv (optional)

Produces a combined workbook with all metric sheets, Blank_Statistics,
QC_Statistics, and a Final_Report (study_sample columns only).
"""

import pandas as pd
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.utils import get_column_letter

# ============================================================
# CONFIGURATION
# ============================================================
def load_parameters(path="input_parameters.tsv"):
    p = Path(path)
    if not p.exists():
        return {}
    df = pd.read_csv(p, sep="\t")
    return dict(zip(df["parameter"].str.strip(), df["value"].astype(str).str.strip()))

params = load_parameters()
output_dir = Path(params.get("output_dir", "./batch_summary_results"))
output_dir.mkdir(parents=True, exist_ok=True)
output_file = output_dir / params.get("combined_output_file", "Combined_Report.xlsx")

key_cols = ["Molecule List Name", "Molecule Name", "Precursor", "Precursor adduct", "Precursor m/z", "SMILES"]
rt_col = "Average RT"

data_sheet_names = [
    "Area", "Height", "Retention_Time", "Mass_Error_PPM",
    "Area_BlankFiltered", "Height_BlankFiltered",
    "Area_BlankCorrected", "Height_BlankCorrected",
]

header_font = Font(bold=True, color="FFFFFF", size=11)
header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
thin_border = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"), bottom=Side(style="thin"),
)

# ============================================================
# LOAD METADATA
# ============================================================
def load_batches(path="batches.tsv"):
    df = pd.read_csv(path, sep="\t")
    df.columns = df.columns.str.strip()
    return df

def load_samples(path="samples.tsv"):
    df = pd.read_csv(path, sep="\t")
    df.columns = df.columns.str.strip()
    if "sample_name" in df.columns and "replicate" not in df.columns:
        df = df.rename(columns={"sample_name": "replicate"})
    df["sample_type"] = df["sample_type"].astype(str).str.strip().str.lower()
    df["use_sample"] = df["use_sample"].astype(str).str.strip().str.lower() == "true"
    return df

def load_heuristic_rules(path="heuristic_rules.tsv"):
    p = Path(path)
    if not p.exists():
        return pd.DataFrame()
    df = pd.read_csv(p, sep="\t")
    df.columns = df.columns.str.strip()
    return df

batches = load_batches()
samples = load_samples()
rules = load_heuristic_rules()

# ============================================================
# HEURISTICS
# ============================================================
def apply_heuristics(df, rules_df):
    if rules_df.empty or df.empty:
        return df
    original_len = len(df)
    for _, rule in rules_df.iterrows():
        rtype = str(rule.get("rule_type", "")).strip().lower()
        mol = str(rule.get("match_molecule_name", "")).strip()
        lst = str(rule.get("match_list_name", "")).strip()
        prec = str(rule.get("match_precursor", "")).strip()
        new_name = str(rule.get("new_molecule_name", "")).strip()
        new_smiles = str(rule.get("new_smiles", "")).strip()

        if not mol:
            continue

        mask = df["Molecule Name"].astype(str).str.lower() == mol.lower()
        if lst and lst.lower() != "nan":
            mask = mask & (df["Molecule List Name"].astype(str) == lst)

        if rtype == "drop":
            df = df[~mask].copy()
        elif rtype == "keep_precursor":
            if prec and prec.lower() != "nan":
                drop_mask = mask & (df["Precursor"].astype(str) != prec)
                df = df[~drop_mask].copy()
            if new_name and new_name.lower() != "nan":
                df.loc[mask, "Molecule Name"] = new_name
            if new_smiles and new_smiles.lower() != "nan":
                df.loc[mask, "SMILES"] = new_smiles
        elif rtype == "rename":
            if new_name and new_name.lower() != "nan":
                df.loc[mask, "Molecule Name"] = new_name
        elif rtype == "fix_smiles":
            if new_smiles and new_smiles.lower() != "nan":
                df.loc[mask, "SMILES"] = new_smiles

    dropped = original_len - len(df)
    if dropped > 0:
        print(f"  Heuristics removed {dropped} rows")
    return df

# ============================================================
# LOAD AND COMBINE
# ============================================================
def get_summary_path(batch_name):
    return output_dir / f"{batch_name}_results_summary.xlsx"

def find_header_row(fpath, sheet_name):
    """Locate the row that contains the real column headers."""
    raw = pd.read_excel(fpath, sheet_name=sheet_name, header=None, nrows=10)
    for i, row in raw.iterrows():
        vals = [str(v).strip() for v in row if pd.notna(v)]
        if "Molecule List Name" in vals and "Molecule Name" in vals:
            return i
    return 3  # fallback

def combine_data_sheets(sheet_name):
    frames = []
    for _, row in batches.iterrows():
        batch_name = str(row["batch_name"]).strip()
        fpath = get_summary_path(batch_name)
        if not fpath.exists():
            print(f"  Warning: missing {fpath}")
            continue
        try:
            header_row = find_header_row(fpath, sheet_name)
            df = pd.read_excel(fpath, sheet_name=sheet_name, header=header_row)
        except Exception as e:
            print(f"  Warning: could not read {sheet_name} from {fpath}: {e}")
            continue
        if df.empty:
            continue
        # Normalize column names (strip whitespace)
        df.columns = [str(c).strip() for c in df.columns]
        # Verify all required key columns are present
        missing = [c for c in key_cols if c not in df.columns]
        if missing:
            raise KeyError(
                f"{fpath.name} sheet '{sheet_name}' is missing required columns: {missing}\n"
                f"Found columns: {list(df.columns[:15])}"
            )
        sample_cols = [c for c in df.columns if c in samples["replicate"].values]
        keep = key_cols + ([rt_col] if rt_col in df.columns else []) + sample_cols
        df = df[keep].copy()
        if rt_col in df.columns:
            df.rename(columns={rt_col: f"{rt_col}_{batch_name}"}, inplace=True)
        frames.append(df)
    if not frames:
        return None
    combined = frames[0]
    for df in frames[1:]:
        combined = pd.merge(combined, df, on=key_cols, how="outer")
    # Average the per-batch RT columns into a single Average RT
    rt_batch_cols = [c for c in combined.columns if c.startswith(rt_col + "_")]
    if rt_batch_cols:
        combined[rt_col] = combined[rt_batch_cols].mean(axis=1)
        combined.drop(columns=rt_batch_cols, inplace=True)
    combined = apply_heuristics(combined, rules)

    # Reorder: key cols, then group summary stats by type across batches,
    # then all individual Area columns, then all individual Height columns.
    summary_cols = [c for c in combined.columns if c not in key_cols and c != rt_col
                     and not str(c).endswith("_Area") and not str(c).endswith("_Height")]
    # Group summary columns by the statistic name (strip leading batch prefix)
    def stat_key(col):
        parts = str(col).split("_", 1)
        return parts[1] if len(parts) > 1 else col
    summary_cols = sorted(summary_cols, key=lambda c: (stat_key(c), c))

    area_cols = sorted([c for c in combined.columns if str(c).endswith("_Area")])
    height_cols = sorted([c for c in combined.columns if str(c).endswith("_Height")])
    ordered = [c for c in key_cols if c in combined.columns]
    if rt_col in combined.columns and rt_col not in ordered:
        idx = ordered.index("Precursor m/z") + 1 if "Precursor m/z" in ordered else len(ordered)
        ordered.insert(idx, rt_col)
    ordered = ordered + summary_cols + area_cols + height_cols
    combined = combined[ordered]
    return combined

def combine_stats_sheet(sheet_name):
    frames = []
    for _, row in batches.iterrows():
        batch_name = str(row["batch_name"]).strip()
        fpath = get_summary_path(batch_name)
        if not fpath.exists():
            continue
        try:
            header_row = find_header_row(fpath, sheet_name)
            df = pd.read_excel(fpath, sheet_name=sheet_name, header=header_row)
        except Exception:
            continue
        if df.empty:
            continue
        df.columns = [str(c).strip() for c in df.columns]
        # Prefix only summary statistic columns that do not already start with the batch name.
        # Individual sample columns already contain the batch name (e.g. B1_pE_QC_01_Area).
        rename = {}
        for c in df.columns:
            if c in key_cols:
                continue
            if c == rt_col:
                rename[c] = f"{rt_col}_{batch_name}"
            elif not str(c).startswith(f"{batch_name}_"):
                rename[c] = f"{batch_name}_{c}"
        df = df.rename(columns=rename)
        frames.append(df)
    if not frames:
        return None
    for df in frames:
        missing = [c for c in key_cols if c not in df.columns]
        if missing:
            raise KeyError(f"Stats sheet missing required columns: {missing}")
    combined = frames[0]
    for df in frames[1:]:
        combined = pd.merge(combined, df, on=key_cols, how="outer")
    rt_batch_cols = [c for c in combined.columns if c.startswith(rt_col + "_")]
    if rt_batch_cols:
        combined[rt_col] = combined[rt_batch_cols].mean(axis=1)
        combined.drop(columns=rt_batch_cols, inplace=True)
    combined = apply_heuristics(combined, rules)

    # Reorder: key cols, then group summary stats by type across batches,
    # then all individual Area columns, then all individual Height columns.
    summary_cols = [c for c in combined.columns if c not in key_cols and c != rt_col
                     and not str(c).endswith("_Area") and not str(c).endswith("_Height")]
    # Group summary columns by the statistic name (strip leading batch prefix)
    def stat_key(col):
        parts = str(col).split("_", 1)
        return parts[1] if len(parts) > 1 else col
    summary_cols = sorted(summary_cols, key=lambda c: (stat_key(c), c))

    area_cols = sorted([c for c in combined.columns if str(c).endswith("_Area")])
    height_cols = sorted([c for c in combined.columns if str(c).endswith("_Height")])
    ordered = [c for c in key_cols if c in combined.columns]
    if rt_col in combined.columns and rt_col not in ordered:
        idx = ordered.index("Precursor m/z") + 1 if "Precursor m/z" in ordered else len(ordered)
        ordered.insert(idx, rt_col)
    ordered = ordered + summary_cols + area_cols + height_cols
    combined = combined[ordered]
    return combined

# ============================================================
# EXCEL WRITING
# ============================================================
def write_combined_sheet(wb, df, sheet_name, title, use_scientific=True, apply_color=True, samples_df=None):
    if df is None or df.empty:
        return
    ws = wb.create_sheet(title=sheet_name)
    ws["A1"] = title
    ws["A1"].font = Font(bold=True, size=14, color="1F4E79")
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max(1, len(df.columns)))

    # Build sample lookup
    sample_lookup = {}
    if samples_df is not None and not samples_df.empty:
        sample_lookup = samples_df.set_index("replicate")[["sample_type", "sample_group"]].to_dict("index")

    # Determine first sample column (after key cols and any summary stats)
    key_count = sum(1 for c in df.columns if c in key_cols)
    # First column that looks like an individual sample (ends with _Area or _Height, or is a known sample)
    first_sample_col = key_count + 1
    for i, col in enumerate(df.columns, start=1):
        if col in key_cols:
            continue
        base = str(col).replace("_Area", "").replace("_Height", "")
        if str(col).endswith("_Area") or str(col).endswith("_Height") or base in sample_lookup:
            first_sample_col = i
            break

    # Row 2: Sample Group
    # Row 3: Sample Type
    # Row 4: column headers (including sample names)
    # Data starts at row 5

    # Labels in the column before samples
    if first_sample_col > 1:
        ws.cell(row=2, column=first_sample_col - 1, value="Sample Group").font = Font(bold=True, italic=True)
        ws.cell(row=3, column=first_sample_col - 1, value="Sample Type").font = Font(bold=True, italic=True)

    # Write headers at row 4
    for c_idx, col_name in enumerate(df.columns, start=1):
        cell = ws.cell(row=4, column=c_idx, value=col_name)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", wrap_text=True)
        cell.border = thin_border

        # Annotation rows for sample columns (strip _Area/_Height suffix if present)
        base_name = str(col_name).replace("_Area", "").replace("_Height", "")
        if c_idx >= first_sample_col and base_name in sample_lookup:
            info = sample_lookup[base_name]
            gcell = ws.cell(row=2, column=c_idx, value=info.get("sample_group", ""))
            tcell = ws.cell(row=3, column=c_idx, value=info.get("sample_type", ""))
            for c in (gcell, tcell):
                c.font = Font(italic=True, size=9)
                c.alignment = Alignment(horizontal="center")
                c.border = thin_border

    # Write data starting at row 5
    for r_idx, row in enumerate(dataframe_to_rows(df, index=False, header=False), start=5):
        for c_idx, value in enumerate(row, start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=value)
            cell.border = thin_border

    num_format = "0.00E+00" if use_scientific else "0.00"
    for row in range(5, ws.max_row + 1):
        for col in range(1, min(5, len(df.columns) + 1)):
            ws.cell(row=row, column=col).font = Font(bold=True)
        for col in range(first_sample_col, len(df.columns) + 1):
            cell = ws.cell(row=row, column=col)
            cell.number_format = num_format
            cell.alignment = Alignment(horizontal="center")

    if apply_color and len(df.columns) >= first_sample_col:
        last_col = get_column_letter(len(df.columns))
        first_letter = get_column_letter(first_sample_col)
        for row_idx in range(5, ws.max_row + 1):
            rule = ColorScaleRule(
                start_type="min", start_color="BDD7EE",
                mid_type="percentile", mid_value=50, mid_color="FFFFFF",
                end_type="max", end_color="F4B183",
            )
            ws.conditional_formatting.add(f"{first_letter}{row_idx}:{last_col}{row_idx}", rule)

    for col in range(1, len(df.columns) + 1):
        letter = get_column_letter(col)
        ws.column_dimensions[letter].width = 28 if col < first_sample_col else 13
    ws.freeze_panes = get_column_letter(first_sample_col) + "5"

def write_final_report(wb, area_corrected_df, samples_df):
    if area_corrected_df is None or area_corrected_df.empty:
        return
    study = samples_df[samples_df["sample_type"] == "study_sample"]
    study_cols = [c for c in area_corrected_df.columns if c in set(study["replicate"])]
    if not study_cols:
        print("  No study_sample columns found for Final_Report")
        return

    meta = [c for c in key_cols if c in area_corrected_df.columns]
    if rt_col in area_corrected_df.columns and rt_col not in meta:
        idx = meta.index("Precursor m/z") + 1 if "Precursor m/z" in meta else len(meta)
        meta.insert(idx, rt_col)
    final = area_corrected_df[meta + study_cols].copy()
    final.insert(len(meta), "# Detections", final[study_cols].notna().sum(axis=1))
    before = len(final)
    final = final[final["# Detections"] > 0].copy()
    print(f"  Final_Report: kept {len(final)} rows (dropped {before - len(final)} with 0 detections)")

    write_combined_sheet(
        wb, final, "Final_Report",
        "Final Report - Area after Blank Subtraction (study_sample only)",
        use_scientific=True, apply_color=True,
        samples_df=samples_df,
    )

# ============================================================
# MAIN
# ============================================================
def main():
    print(f"Summary directory: {output_dir.resolve()}")
    print(f"Output file: {output_file.resolve()}")
    print(f"Batches: {len(batches)}")
    print(f"Heuristic rules: {len(rules)}")

    wb = Workbook()
    wb.remove(wb.active)

    for sheet in data_sheet_names:
        print(f"Combining {sheet}...")
        combined = combine_data_sheets(sheet)
        if combined is not None and len(combined) > 0:
            use_sci = sheet != "Mass_Error_PPM"
            apply_col = sheet in [
                "Area", "Height",
                "Area_BlankFiltered", "Height_BlankFiltered",
                "Area_BlankCorrected", "Height_BlankCorrected",
            ]
            write_combined_sheet(
                wb, combined, f"{sheet}_Combined",
                f"{sheet} - Combined",
                use_scientific=use_sci, apply_color=apply_col,
                samples_df=samples,
            )
            print(f"  {sheet}: {len(combined)} rows")

    print("Combining Blank_Statistics...")
    blank = combine_stats_sheet("Blank_Statistics")
    if blank is not None and len(blank) > 0:
        write_combined_sheet(
            wb, blank, "Blank_Statistics_Combined",
            "Blank Statistics - Combined",
            use_scientific=False, apply_color=False,
            samples_df=samples,
        )
        print(f"  Blank_Statistics: {len(blank)} rows")

    print("Combining QC_Statistics...")
    # QC statistics sheet is expected to exist in the per-batch files
    # (if the per-batch script was updated to produce it). Otherwise skipped.
    qc = combine_stats_sheet("QC_Statistics")
    if qc is not None and len(qc) > 0:
        write_combined_sheet(
            wb, qc, "QC_Statistics_Combined",
            "QC Statistics - Combined",
            use_scientific=False, apply_color=False,
            samples_df=samples,
        )
        print(f"  QC_Statistics: {len(qc)} rows")
    else:
        print("  QC_Statistics sheet not found in batch files (skipped)")

    # Final report from Area_BlankCorrected
    area_corr = combine_data_sheets("Area_BlankCorrected")
    write_final_report(wb, area_corr, samples)

    wb.save(output_file)
    print(f"\nSaved: {output_file}")

if __name__ == "__main__":
    main()
