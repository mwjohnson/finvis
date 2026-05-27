import csv
import logging
from io import StringIO
from pathlib import Path

import chardet
import pandas as pd


def detect_encoding(path):
    with open(path, "rb") as f:
        raw = f.read(50000)
    return chardet.detect(raw)["encoding"]


import re


def fix_merchant_commas(line):
    # Only process rows that start with a date
    if not re.match(r"^\d{4}/\d{2}/\d{2},", line):
        return line

    parts = line.split(",")

    # If the third field is numeric, the row is already correct
    if len(parts) > 2:
        third = parts[2].replace(" ", "").replace("　", "")
        if third.isdigit():
            return line

    # Otherwise, merge fields 1..N until we hit a numeric field
    merged = [parts[0]]  # date
    merchant_parts = []

    # Start scanning from column 1
    for p in parts[1:]:
        cleaned = p.replace(" ", "").replace("　", "")
        if cleaned.isdigit():
            # Found the price → stop merging
            merged.append(" ".join(merchant_parts).strip())
            merged.append(p)
            break
        else:
            merchant_parts.append(p)
    else:
        # No numeric field found → leave unchanged
        return line

    # Append remaining fields after the price
    price_index = 1 + len(merchant_parts)
    merged.extend(parts[price_index + 1:])

    return ",".join(merged)


def clean_raw_text(path, encoding):
    with open(path, "r", encoding=encoding, errors="replace") as f:
        text = f.read()

    text = text.replace("\x00", "")  # remove nulls
    text = text.replace("\r\n", "\n").replace("\r", "\n")  # normalize newlines
    # Apply merchant fix line-by-line
    fixed_lines = []
    for line in text.split("\n"):
        result = fix_merchant_commas(line)
        fixed_lines.append(result)
    return "\n".join(fixed_lines)


def fix_quotes(lines):
    fixed = []
    buffer = ""

    for line in lines:
        if buffer:
            buffer += line
            if buffer.count('"') % 2 == 0:
                fixed.append(buffer)
                buffer = ""
        else:
            if line.count('"') % 2 == 1:
                buffer = line
            else:
                fixed.append(line)

    if buffer:
        fixed.append(buffer)

    return fixed


def normalize_columns(lines):
    reader = csv.reader(lines)
    rows = list(reader)
    max_cols = max(len(r) for r in rows)

    normalized = []
    for r in rows:
        if len(r) < max_cols:
            r += [""] * (max_cols - len(r))
        elif len(r) > max_cols:
            r = r[:max_cols]
        normalized.append(r)

    return normalized


def rows_to_df(rows):
    output = StringIO()
    writer = csv.writer(output)
    writer.writerows(rows)
    output.seek(0)
    return pd.read_csv(output, header=None)


def assign_column_names(df):
    BASE_COLS = [
        "date",
        "store_raw",
        "amount",
        "count1",
        "count2",
        "amount_confirmed",
        "notes",
        "notes2"
    ]

    num_cols = len(df.columns)

    if num_cols <= len(BASE_COLS):
        df.columns = BASE_COLS[:num_cols]
    else:
        # Generate extra column names dynamically
        extra = [f"extra_{i}" for i in range(num_cols - len(BASE_COLS))]
        df.columns = BASE_COLS + extra

    return df


def parse_dates(df):
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    return df


MAPPING_PATH = Path("data/mapping.csv")

# Load mapping once at import time
category_df = pd.read_csv(MAPPING_PATH)
store_to_category = dict(zip(category_df["store"], category_df["category"]))


def assign_category(df):
    df["category"] = df["store_raw"].map(store_to_category).fillna("Uncategorized")
    return df


def drop_summary_row(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    try:
        parsed = pd.to_datetime(df.iloc[:, 0], format="%Y/%m/%d", errors="coerce")  # Try parsing the date column
    except Exception as e:
        logging.info(f"{e}")
    df = df[~parsed.isna()].reset_index(drop=True)  # Keep only rows where the date parsed successfully
    return df


def fix_square_store_names(df):
    # Identify rows where the merchant is the full-width "Ｓｑｕａｒｅ"
    names = ['Ｓｔｒｉｐｅ', 'Ｓｑｕａｒｅ']
    for name in names:
        mask = df["store_raw"] == name

        # Extract the real store name from notes
        real_names = df.loc[mask, "notes"].astype(str).str.strip()

        # Build the combined merchant name
        df.loc[mask, "store_raw"] = name + '-' + real_names

    return df


def load_sanitized_csv(path):
    enc = detect_encoding(path)
    text = clean_raw_text(path, enc)
    lines = text.split("\n")
    lines = fix_quotes(lines)
    rows = normalize_columns(lines)
    df = rows_to_df(rows)
    df["original_row"] = df.index + 1
    df = df.iloc[1:].reset_index(drop=True)
    df = drop_summary_row(df)
    df = assign_column_names(df)
    df = fix_square_store_names(df)
    df = parse_dates(df)
    df = assign_category(df)
    return df
