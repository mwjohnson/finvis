from pathlib import Path
import pandas as pd
from sanitizer import load_sanitized_csv


def find_all_csvs(root_folder):
    root = Path(root_folder)
    return list(root.rglob("*.csv"))


def load_all_data(root_folder):
    csv_files = find_all_csvs(root_folder)
    frames = []

    for file in csv_files:
        try:
            df = load_sanitized_csv(file)

            # Optional: add metadata like year or source file
            df["source_file"] = str(file)
            df["year"] = file.parts[-2]  # assumes /root/2024/file.csv

            frames.append(df)

        except Exception as e:
            print(f"Error processing {file}: {e}")

    if frames:
        return pd.concat(frames, ignore_index=True)
    else:
        return pd.DataFrame()


def print_unique_stores(df):
    unique_stores = df["store_raw"].sort_values().unique()
    #for s in unique_stores:
    #  print(s)

    return unique_stores


def dedupe_mapping_csv(path="data/mapping.csv"):
    # Load the CSV
    df = pd.read_csv(path)

    # Normalize store column (strip whitespace)
    df["store"] = df["store"].astype(str).str.strip()

    # Drop duplicate store names, keeping the first occurrence
    df = df.drop_duplicates(subset=["store"], keep="first")

    # Sort alphabetically for readability
    df = df.sort_values("store").reset_index(drop=True)

    # Save back to the same file
    df.to_csv(path, index=False)

    return df

def find_missing_stores(df_map, unique):
    # Convert df_map store column to a set
    mapped = set(df_map["store"].astype(str).str.strip())

    # Convert unique ndarray to a set
    unique_set = set(str(x).strip() for x in unique)

    # Stores that appear in unique but not in df_map
    missing = unique_set - mapped

    return sorted(missing)

def print_missing_stores(df_map, unique):
    missing_stores = find_missing_stores(df_map, unique)
    print("Missing stores:")
    for s in missing_stores:
        print(s)

def check_missing(df):
    unique = print_unique_stores(df)
    df_map = dedupe_mapping_csv(path="C:/mwj/finance/data/mapping.csv")
    print_missing_stores(df_map, unique)

def main():
    df = load_all_data("C:/mwj/finance/data")
    df.to_csv("C:/mwj/finance/data/transactions.csv", index=False)
    print('main')





if __name__ == "__main__":
    main()
    print('wait')



