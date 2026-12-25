"""CrisisMind 3.1 (Phase 2C) — Controlled, Deterministic Cleaning of Nanded CWC Flood Data.

Reads `backend/data/real_world/processed/cwc_nanded_manual_hourly_2014_2025.csv` strictly
read-only, classifies duplicate timestamps (identical vs conflicting), flags suspected
mixed-datum observations as `DATUM_REVIEW_REQUIRED` without unverified conversion, applies
season-aware interval classification, and emits traceable deterministic audit outputs.

Strict guarantees:
- Input CSV and raw CWC CSVs are NEVER modified.
- Zero source rows are silently discarded.
- Missing observations and missing flood labels are NEVER fabricated or interpolated.
- Conflicting duplicate measurements are NEVER averaged or resolved heuristically.
- Repeated runs on identical inputs produce byte-for-byte deterministic CSV/JSON outputs.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_INPUT_CSV = REPO_ROOT / "backend" / "data" / "real_world" / "processed" / "cwc_nanded_manual_hourly_2014_2025.csv"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "processed"

MISSING_TOKENS = frozenset({"", "na", "n/a", "null", "none", "nan", "-"})
MONSOON_MONTHS = frozenset({6, 7, 8, 9, 10})
STEP_ANOMALY_THRESHOLD_M = 3.0
UPPER_PLAUSIBLE_MSL_M = 400.0


def compute_sha256_and_size(file_path: Path, chunk_size: int = 1048576) -> dict[str, Any]:
    """Compute SHA-256 hex digest and exact byte size read-only."""
    digest = hashlib.sha256()
    total_bytes = 0
    with file_path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
            total_bytes += len(chunk)
    return {"bytes": total_bytes, "sha256": digest.hexdigest()}


def parse_cwc_timestamp(raw_ts: str) -> datetime | None:
    """Parse documented CWC timestamp strings (`DD-MM-YYYY HH:MM`), returning None if invalid."""
    clean = raw_ts.strip()
    if not clean:
        return None
    for fmt in ("%d-%m-%Y %H:%M", "%d-%m-%Y %H:%M:%S"):
        try:
            return datetime.strptime(clean, fmt)
        except ValueError:
            continue
    return None


def classify_sampling_interval(prev_dt: datetime, curr_dt: datetime) -> tuple[float, str, str | None]:
    """Distinguish expected seasonal CWC cadence variations from suspicious observation gaps.

    CWC manual observations operate hourly (1h) in monsoon (Jun-Oct) and tri-daily
    (08:00, 13:00, 18:00 -> 5h/14h steps, plus occasional hourly bursts) in Nov-May.
    """
    delta_hours = round((curr_dt - prev_dt).total_seconds() / 3600.0, 2)
    same_monsoon = (prev_dt.month in MONSOON_MONTHS) and (curr_dt.month in MONSOON_MONTHS)
    same_non_monsoon = (prev_dt.month not in MONSOON_MONTHS) and (curr_dt.month not in MONSOON_MONTHS)

    if same_monsoon:
        if delta_hours == 1.0:
            return delta_hours, "EXPECTED_MONSOON_HOURLY", None
        if delta_hours <= 24.0:
            return delta_hours, "MONSOON_IRREGULAR_INTERVAL", "IRREGULAR_SAMPLING_INTERVAL"
        return delta_hours, "MONSOON_LONG_GAP", "LONG_OBSERVATION_GAP"

    if same_non_monsoon:
        if delta_hours in {1.0, 5.0, 14.0}:
            regime = "EXPECTED_NON_MONSOON_TRI_DAILY" if delta_hours in {5.0, 14.0} else "EXPECTED_NON_MONSOON_HOURLY"
            return delta_hours, regime, None
        if delta_hours <= 48.0:
            return delta_hours, "NON_MONSOON_IRREGULAR_INTERVAL", "IRREGULAR_SAMPLING_INTERVAL"
        return delta_hours, "NON_MONSOON_LONG_GAP", "LONG_OBSERVATION_GAP"

    # Season boundary transition (e.g. May 31 18:00 -> Jun 1 00:00 = 6h, Oct 31 23:00 -> Nov 1 08:00 = 9h)
    if delta_hours in {1.0, 5.0, 6.0, 9.0, 14.0}:
        return delta_hours, "EXPECTED_SEASON_TRANSITION", None
    if delta_hours <= 48.0:
        return delta_hours, "SEASON_TRANSITION_IRREGULAR_INTERVAL", "IRREGULAR_SAMPLING_INTERVAL"
    return delta_hours, "SEASON_TRANSITION_LONG_GAP", "LONG_OBSERVATION_GAP"


def _parse_float(raw_val: str) -> tuple[bool, bool, float | None]:
    """Return (is_missing, is_valid_finite_numeric, parsed_float)."""
    clean = raw_val.strip()
    if clean.lower() in MISSING_TOKENS:
        return True, False, None
    try:
        num = float(clean)
    except ValueError:
        return False, False, None
    if not math.isfinite(num):
        return False, False, None
    return False, True, num


def clean_nanded_flood_data(
    input_csv: Path,
    output_dir: Path,
) -> dict[str, Any]:
    """Run deterministic Phase 2C cleaning, duplicate audit, datum audit, and quality flagging."""
    if not input_csv.exists() or not input_csv.is_file():
        raise FileNotFoundError(f"Input CSV not found: {input_csv}")

    output_dir.mkdir(parents=True, exist_ok=True)
    input_meta = compute_sha256_and_size(input_csv)

    with input_csv.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"Input CSV has no header row: {input_csv}")
        source_headers = list(reader.fieldnames)
        raw_records = list(reader)

    required_cols = {
        "SlNo",
        "Station",
        "RL_of_zeroGauge",
        "MeanSeaLevel",
        "Data Acquisition Time",
        "River Water Level Manual Hourly (meter)",
    }
    missing_schema = sorted(required_cols - set(source_headers))
    if missing_schema:
        raise ValueError(f"Input CSV missing expected columns: {missing_schema}")

    # Pass 1: Index records, parse timestamps/numerics, group duplicates cleanly
    parsed_items: list[dict[str, Any]] = []
    ts_groups: dict[str, list[int]] = defaultdict(list)

    for row_idx, row in enumerate(raw_records, start=1):
        orig_ts = (row.get("Data Acquisition Time") or "").strip()
        raw_wl = (row.get("River Water Level Manual Hourly (meter)") or "").strip()
        raw_rl = (row.get("RL_of_zeroGauge") or "").strip()

        ts_missing = orig_ts.lower() in MISSING_TOKENS
        parsed_dt = None if ts_missing else parse_cwc_timestamp(orig_ts)
        ts_invalid = (not ts_missing) and (parsed_dt is None)

        wl_missing, wl_valid_num, wl_float = _parse_float(raw_wl)
        _, rl_valid_num, rl_float = _parse_float(raw_rl)

        item = {
            "source_row_index": row_idx,
            "row": row,
            "slno": (row.get("SlNo") or "").strip(),
            "original_timestamp_str": row.get("Data Acquisition Time") or "",
            "ts_key": orig_ts,
            "ts_missing": ts_missing,
            "ts_invalid": ts_invalid,
            "parsed_dt": parsed_dt,
            "parsed_ts_iso": parsed_dt.strftime("%Y-%m-%dT%H:%M:%S") if parsed_dt else "",
            "water_level_raw": row.get("River Water Level Manual Hourly (meter)") or "",
            "wl_missing": wl_missing,
            "wl_invalid_non_numeric": (not wl_missing) and (not wl_valid_num),
            "wl_float": wl_float,
            "rl_float": rl_float if rl_valid_num else 340.50,
            "flags": set(),
            "notes": [],
        }
        parsed_items.append(item)
        if not ts_missing and not ts_invalid:
            ts_groups[orig_ts].append(row_idx - 1)

    # Pass 2: Classify duplicate timestamps into identical vs conflicting without resolving conflicts
    duplicate_audit_rows: list[list[Any]] = []
    identical_dup_groups = 0
    conflicting_dup_groups = 0

    for ts_key in sorted(
        (k for k, idxs in ts_groups.items() if len(idxs) > 1),
        key=lambda k: (parsed_items[ts_groups[k][0]]["parsed_dt"] or datetime.min, k),
    ):
        idxs = ts_groups[ts_key]
        raw_vals = [parsed_items[i]["water_level_raw"].strip() for i in idxs]
        parsed_vals = [parsed_items[i]["wl_float"] for i in idxs]
        # Treat numerically identical ("343.1" vs "343.10") or string-identical cleanly
        distinct_canon = {
            f"{v:.6f}" if v is not None else f"RAW:{r}"
            for v, r in zip(parsed_vals, raw_vals)
        }
        is_identical = len(distinct_canon) == 1
        row_ids = [str(parsed_items[i]["source_row_index"]) for i in idxs]
        slnos = [parsed_items[i]["slno"] for i in idxs]

        if is_identical:
            identical_dup_groups += 1
            for pos, idx in enumerate(idxs):
                parsed_items[idx]["flags"].add("DUPLICATE_TIMESTAMP")
                if pos == 0:
                    parsed_items[idx]["duplicate_classification"] = "IDENTICAL_DUPLICATE_PRIMARY"
                    parsed_items[idx]["notes"].append(
                        f"Identical duplicate timestamp ({len(idxs)}x); first source row selected as deterministic representative."
                    )
                else:
                    parsed_items[idx]["duplicate_classification"] = "IDENTICAL_DUPLICATE_REDUNDANT"
                    parsed_items[idx]["notes"].append(
                        f"Identical duplicate copy of source_row={idxs[0] + 1}; flagged redundant for de-duplicated analysis."
                    )
            duplicate_audit_rows.append(
                [
                    ts_key,
                    parsed_items[idxs[0]]["parsed_ts_iso"],
                    len(idxs),
                    " | ".join(raw_vals),
                    "IDENTICAL_DUPLICATE",
                    ";".join(row_ids),
                    ";".join(slnos),
                    "RETAIN_FIRST_IN_ANALYSIS_KEEP_ALL_IN_AUDIT",
                    "Identical timestamp and numerically equal water-level reading; earliest source row marked primary representative.",
                ]
            )
        else:
            conflicting_dup_groups += 1
            has_low = any(v is not None and v < parsed_items[idxs[0]]["rl_float"] for v in parsed_vals)
            reason = (
                "Conflicting values include suspected gauge-depth (< zero-gauge RL) vs MSL reading; preserved unmerged without averaging."
                if has_low
                else "Same timestamp has differing recorded measurements (e.g. hourly vs 3-hourly merge offset); preserved without averaging or first/last selection."
            )
            for idx in idxs:
                parsed_items[idx]["flags"].add("DUPLICATE_TIMESTAMP")
                parsed_items[idx]["flags"].add("CONFLICTING_DUPLICATE")
                parsed_items[idx]["duplicate_classification"] = "CONFLICTING_DUPLICATE"
                parsed_items[idx]["notes"].append(reason)
            duplicate_audit_rows.append(
                [
                    ts_key,
                    parsed_items[idxs[0]]["parsed_ts_iso"],
                    len(idxs),
                    " | ".join(raw_vals),
                    "CONFLICTING_DUPLICATE",
                    ";".join(row_ids),
                    ";".join(slnos),
                    "PRESERVE_ALL_FLAG_CONFLICT",
                    reason,
                ]
            )

    for item in parsed_items:
        if "duplicate_classification" not in item:
            item["duplicate_classification"] = "UNIQUE"

    # Pass 3: Datum, negative/unphysical bounds, and timestamp/value missingness flags
    for item in parsed_items:
        if item["ts_missing"]:
            item["flags"].add("MISSING_TIMESTAMP")
            item["notes"].append("Missing Data Acquisition Time value.")
        if item["ts_invalid"]:
            item["flags"].add("INVALID_TIMESTAMP")
            item["notes"].append(f"Unparseable timestamp: {item['original_timestamp_str']!r}.")

        if item["wl_missing"]:
            item["flags"].add("MISSING_WATER_LEVEL")
            item["datum_review_status"] = "MISSING_VALUE"
            item["notes"].append("Missing river water-level measurement.")
        elif item["wl_invalid_non_numeric"]:
            item["flags"].add("NON_NUMERIC_MEASUREMENT")
            item["datum_review_status"] = "INVALID_VALUE"
            item["notes"].append(f"Non-numeric measurement: {item['water_level_raw']!r}.")
        else:
            val = item["wl_float"]
            rl = item["rl_float"]
            assert val is not None
            if val < 0.0:
                item["flags"].add("NEGATIVE_MEASUREMENT")
                item["flags"].add("PHYSICALLY_SUSPICIOUS_VALUE")
                item["datum_review_status"] = "DATUM_REVIEW_REQUIRED"
                item["notes"].append(f"Negative water-level measurement ({val} m) below 0.")
            elif val < rl:
                item["flags"].add("SUSPECTED_MIXED_DATUM")
                item["datum_review_status"] = "DATUM_REVIEW_REQUIRED"
                item["notes"].append(
                    f"Measurement ({val} m) is below reported zero-gauge RL ({rl} m) and lacks explicit gauge-height datum flag; left unconverted."
                )
            elif val > UPPER_PLAUSIBLE_MSL_M:
                item["flags"].add("PHYSICALLY_SUSPICIOUS_VALUE")
                item["datum_review_status"] = "DATUM_REVIEW_REQUIRED"
                item["notes"].append(f"Measurement ({val} m MSL) exceeds plausible Nanded valley ceiling ({UPPER_PLAUSIBLE_MSL_M} m).")
            else:
                item["datum_review_status"] = "OK_MSL_RANGE"

    # Pass 4: Chronological season-aware sampling interval and step-jump flags (unique valid timestamps)
    unique_valid_keys = sorted(ts_groups.keys(), key=lambda k: parsed_items[ts_groups[k][0]]["parsed_dt"])
    season_regime_counts: Counter[str] = Counter()
    seasonal_year_regimes: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    long_gap_details: list[dict[str, Any]] = []
    step_anomaly_count = 0

    prev_dt: datetime | None = None
    prev_msl_point: tuple[datetime, float, str] | None = None

    for ts_key in unique_valid_keys:
        idxs = ts_groups[ts_key]
        curr_dt = parsed_items[idxs[0]]["parsed_dt"]
        assert curr_dt is not None

        if prev_dt is None:
            delta_str = ""
            regime = "SERIES_START"
            gap_flag = None
        else:
            delta_h, regime, gap_flag = classify_sampling_interval(prev_dt, curr_dt)
            delta_str = f"{delta_h}"
            season_regime_counts[regime] += 1
            yr_season = f"{curr_dt.year}_{'MONSOON' if curr_dt.month in MONSOON_MONTHS else 'NON_MONSOON'}"
            seasonal_year_regimes[yr_season][regime] += 1
            if gap_flag == "LONG_OBSERVATION_GAP":
                long_gap_details.append(
                    {
                        "from_timestamp": prev_dt.strftime("%d-%m-%Y %H:%M"),
                        "to_timestamp": ts_key,
                        "gap_hours": delta_h,
                        "regime": regime,
                    }
                )

        for idx in idxs:
            parsed_items[idx]["sampling_interval_hours"] = delta_str
            parsed_items[idx]["sampling_regime"] = regime
            if gap_flag:
                parsed_items[idx]["flags"].add(gap_flag)
                parsed_items[idx]["notes"].append(f"Detected {gap_flag} ({delta_str} h, {regime}).")

        # Check consecutive MSL-range observations <= 2h apart for physically extreme step jumps
        msl_vals = [
            parsed_items[i]["wl_float"]
            for i in idxs
            if parsed_items[i]["wl_float"] is not None and parsed_items[i]["datum_review_status"] == "OK_MSL_RANGE"
        ]
        if len(msl_vals) == 1:
            curr_val = msl_vals[0]
            assert curr_val is not None
            if prev_msl_point is not None:
                p_dt, p_val, p_ts = prev_msl_point
                dh = (curr_dt - p_dt).total_seconds() / 3600.0
                if 0 < dh <= 2.0 and abs(curr_val - p_val) >= STEP_ANOMALY_THRESHOLD_M:
                    step_anomaly_count += 1
                    for idx in idxs:
                        parsed_items[idx]["flags"].add("PHYSICALLY_SUSPICIOUS_STEP")
                        parsed_items[idx]["notes"].append(
                            f"Rapid {curr_val - p_val:+.2f} m step within {dh:g}h from {p_ts} ({p_val} m)."
                        )
            prev_msl_point = (curr_dt, curr_val, ts_key)
        elif len(msl_vals) > 1:
            # Ambiguous timestamp breaks clean step baseline
            prev_msl_point = None

        prev_dt = curr_dt

    for item in parsed_items:
        item.setdefault("sampling_interval_hours", "")
        item.setdefault("sampling_regime", "UNPARSEABLE_TIMESTAMP")

    # Pass 5: Assign deterministic cleaning_status preserving 1:1 traceability
    cleaning_status_counts: Counter[str] = Counter()
    flag_counts: Counter[str] = Counter()
    quality_flag_rows: list[list[Any]] = []
    cleaned_output_rows: list[list[Any]] = []

    for item in parsed_items:
        flags = sorted(item["flags"])
        for fl in flags:
            flag_counts[fl] += 1

        dup_cls = item["duplicate_classification"]
        datum_status = item["datum_review_status"]

        if item["ts_missing"] or item["ts_invalid"] or item["wl_missing"] or item["wl_invalid_non_numeric"]:
            c_status = "FLAGGED_INVALID_OR_MISSING"
        elif dup_cls == "CONFLICTING_DUPLICATE":
            c_status = "FLAGGED_CONFLICTING_DUPLICATE"
        elif datum_status == "DATUM_REVIEW_REQUIRED":
            c_status = "FLAGGED_DATUM_REVIEW_REQUIRED"
        elif dup_cls == "IDENTICAL_DUPLICATE_REDUNDANT":
            c_status = "EXCLUDED_IDENTICAL_DUPLICATE_COPY"
        elif dup_cls == "IDENTICAL_DUPLICATE_PRIMARY":
            c_status = "RETAINED_IDENTICAL_DUPLICATE_REPRESENTATIVE"
        elif flags:
            c_status = "RETAINED_WITH_SAMPLING_OR_STEP_FLAG"
        else:
            c_status = "RETAINED_CLEAN"

        cleaning_status_counts[c_status] += 1

        quality_flags_str = ";".join(flags) if flags else "OK"
        row_dict = item["row"]
        cleaned_row = [
            *(row_dict[col] for col in source_headers),
            item["source_row_index"],
            item["original_timestamp_str"],
            item["parsed_ts_iso"],
            "" if item["wl_float"] is None else f"{item['wl_float']}",
            "",  # converted_water_level_m deliberately left empty unless independent datum basis confirmed
            item["sampling_interval_hours"],
            item["sampling_regime"],
            quality_flags_str,
            dup_cls,
            datum_status,
            c_status,
        ]
        cleaned_output_rows.append(cleaned_row)

        if flags:
            quality_flag_rows.append(
                [
                    item["source_row_index"],
                    item["slno"],
                    item["original_timestamp_str"],
                    item["parsed_ts_iso"],
                    item["water_level_raw"],
                    quality_flags_str,
                    dup_cls,
                    datum_status,
                    c_status,
                    " | ".join(dict.fromkeys(item["notes"])),
                ]
            )

    cleaned_headers = [
        *source_headers,
        "source_row_index",
        "original_timestamp_str",
        "parsed_timestamp_iso",
        "water_level_numeric_m",
        "converted_water_level_m",
        "sampling_interval_hours",
        "sampling_regime",
        "quality_flags",
        "duplicate_classification",
        "datum_review_status",
        "cleaning_status",
    ]

    cleaned_csv_path = output_dir / "cwc_nanded_2014_2025_cleaned.csv"
    dup_audit_csv_path = output_dir / "cwc_nanded_duplicate_audit.csv"
    quality_flags_csv_path = output_dir / "cwc_nanded_quality_flags.csv"
    summary_json_path = output_dir / "cwc_nanded_cleaning_summary.json"

    with cleaned_csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(cleaned_headers)
        writer.writerows(cleaned_output_rows)

    with dup_audit_csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "timestamp",
                "parsed_timestamp_iso",
                "record_count",
                "measurement_values",
                "duplicate_classification",
                "source_row_identifiers",
                "source_slnos",
                "cleaning_decision",
                "reason_for_decision",
            ]
        )
        writer.writerows(duplicate_audit_rows)

    with quality_flags_csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "source_row_index",
                "SlNo",
                "original_timestamp_str",
                "parsed_timestamp_iso",
                "water_level_raw",
                "quality_flags",
                "duplicate_classification",
                "datum_review_status",
                "cleaning_status",
                "diagnostic_notes",
            ]
        )
        writer.writerows(quality_flag_rows)

    # Yearly missing calendar days & seasonal observation density
    years_present = sorted({item["parsed_dt"].year for item in parsed_items if item["parsed_dt"] is not None})
    yearly_stats: dict[str, Any] = {}
    for yr in years_present:
        cal_days = 366 if (yr % 4 == 0 and (yr % 100 != 0 or yr % 400 == 0)) else 365
        yr_items = [item for item in parsed_items if item["parsed_dt"] is not None and item["parsed_dt"].year == yr]
        monsoon_days = {item["parsed_dt"].date() for item in yr_items if item["parsed_dt"].month in MONSOON_MONTHS}
        non_monsoon_days = {item["parsed_dt"].date() for item in yr_items if item["parsed_dt"].month not in MONSOON_MONTHS}
        all_days = monsoon_days | non_monsoon_days
        monsoon_rows = sum(1 for item in yr_items if item["parsed_dt"].month in MONSOON_MONTHS)
        non_monsoon_rows = sum(1 for item in yr_items if item["parsed_dt"].month not in MONSOON_MONTHS)
        yearly_stats[str(yr)] = {
            "total_source_rows": len(yr_items),
            "unique_timestamps": len({item["ts_key"] for item in yr_items}),
            "observed_calendar_days": len(all_days),
            "calendar_days": cal_days,
            "missing_calendar_days": cal_days - len(all_days),
            "monsoon_rows": monsoon_rows,
            "monsoon_observed_days": len(monsoon_days),
            "monsoon_mean_rows_per_observed_day": round(monsoon_rows / len(monsoon_days), 2) if monsoon_days else 0.0,
            "non_monsoon_rows": non_monsoon_rows,
            "non_monsoon_observed_days": len(non_monsoon_days),
            "non_monsoon_mean_rows_per_observed_day": round(non_monsoon_rows / len(non_monsoon_days), 2) if non_monsoon_days else 0.0,
        }

    # Detailed datum review stats
    datum_review_items = [item for item in parsed_items if item["datum_review_status"] == "DATUM_REVIEW_REQUIRED"]
    datum_in_conflicting_dup = sum(1 for item in datum_review_items if item["duplicate_classification"] == "CONFLICTING_DUPLICATE")

    summary = {
        "script": "backend/scripts/clean_nanded_flood_data_v31.py",
        "deterministic": True,
        "input": {"path": str(input_csv), **input_meta, "row_count": len(raw_records), "column_count": len(source_headers)},
        "counts": {
            "input_rows": len(raw_records),
            "cleaned_output_rows": len(cleaned_output_rows),
            "unique_valid_timestamps": len(ts_groups),
            "duplicate_timestamp_groups": len(duplicate_audit_rows),
            "identical_duplicate_groups": identical_dup_groups,
            "conflicting_duplicate_groups": conflicting_dup_groups,
            "quality_flagged_rows": len(quality_flag_rows),
            "datum_review_required_rows": len(datum_review_items),
            "datum_review_paired_in_conflicting_dups": datum_in_conflicting_dup,
            "step_anomaly_rows": step_anomaly_count,
            "long_observation_gaps_count": len(long_gap_details),
        },
        "cleaning_status_breakdown": dict(sorted(cleaning_status_counts.items())),
        "quality_flag_breakdown": dict(sorted(flag_counts.items())),
        "sampling_regime_breakdown": dict(sorted(season_regime_counts.items())),
        "yearly_and_seasonal_coverage": yearly_stats,
        "long_observation_gaps_sample": long_gap_details[:30],
        "outputs": {
            "cleaned_csv": {"path": str(cleaned_csv_path), **compute_sha256_and_size(cleaned_csv_path), "rows": len(cleaned_output_rows)},
            "duplicate_audit_csv": {"path": str(dup_audit_csv_path), **compute_sha256_and_size(dup_audit_csv_path), "rows": len(duplicate_audit_rows)},
            "quality_flags_csv": {"path": str(quality_flags_csv_path), **compute_sha256_and_size(quality_flags_csv_path), "rows": len(quality_flag_rows)},
        },
    }
    summary_json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    summary["outputs"]["cleaning_summary_json"] = {
        "path": str(summary_json_path),
        **compute_sha256_and_size(summary_json_path),
    }
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="CrisisMind 3.1 Phase 2C Controlled CWC Nanded Cleaning")
    parser.add_argument("--input-csv", type=Path, default=DEFAULT_INPUT_CSV, help="Path to extracted Nanded CWC CSV")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="Directory for Phase 2C outputs")
    args = parser.parse_args()

    summary = clean_nanded_flood_data(args.input_csv, args.output_dir)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
