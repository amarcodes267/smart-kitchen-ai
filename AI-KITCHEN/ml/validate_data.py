"""
Data Quality & Integrity Validation Script
Performs schema validation, duplicate detection, missing value checks,
and numerical range audits across raw, train, val, and test splits.
"""

from pathlib import Path
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"


def validate_split(file_path: Path, name: str) -> dict:
    if not file_path.exists():
        raise FileNotFoundError(f"Missing dataset file: {file_path}")

    df = pd.read_csv(file_path)
    print(f"\n--- Validating {name} ({file_path.name}) ---")
    print(f"Row count: {len(df)}")
    print(f"Column count: {len(df.columns)}")

    # 1. Missing Values Check
    null_counts = df.isnull().sum()
    total_nulls = int(null_counts.sum())
    assert total_nulls == 0, f"Found {total_nulls} null values in {name}!"
    print("✓ Missing values check: 0 nulls detected.")

    # 2. Duplicate Detection
    duplicates = int(df.duplicated(subset=["date", "kitchen_id", "menu_item_id"]).sum())
    assert duplicates == 0, f"Found {duplicates} duplicate key records in {name}!"
    print("✓ Duplicate keys check: 0 duplicates detected.")

    # 3. Target Range Audit
    assert (df["quantity_sold"] >= 0).all(), f"Found negative sales in {name}!"
    print(f"✓ Target variable (quantity_sold) range: [{df['quantity_sold'].min()} to {df['quantity_sold'].max()}], mean: {df['quantity_sold'].mean():.2f}")

    # 4. Feature Audits
    assert df["day_of_week"].between(0, 6).all(), "Invalid day_of_week!"
    assert df["month"].between(1, 12).all(), "Invalid month!"
    assert (df["previous_sales"] >= 0).all(), "Invalid previous_sales!"
    assert (df["rolling_7_day_avg"] >= 0).all(), "Invalid rolling_7_day_avg!"
    print("✓ Numerical feature ranges valid.")

    return {
        "name": name,
        "rows": len(df),
        "columns": list(df.columns),
        "nulls": total_nulls,
        "duplicates": duplicates
    }


def validate_all():
    raw_path = DATA_DIR / "raw" / "kitchen_demand_dataset.csv"
    train_path = DATA_DIR / "train" / "train.csv"
    val_path = DATA_DIR / "validation" / "val.csv"
    test_path = DATA_DIR / "test" / "test.csv"

    validate_split(raw_path, "Raw Dataset")
    validate_split(train_path, "Train Split")
    validate_split(val_path, "Validation Split")
    validate_split(test_path, "Test Split")

    print("\n==========================================")
    print("✓ ALL DATA VALIDATION CHECKS PASSED 100%")
    print("==========================================")


if __name__ == "__main__":
    validate_all()

