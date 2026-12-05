"""
Reproducible Commercial Restaurant Demand Dataset Generator
Creates a realistic, high-fidelity daily time-series sales dataset
incorporating day-of-week seasonality, annual trends, promotions,
weather factors, and autoregressive lag momentum.
"""

from pathlib import Path
import numpy as np
import pandas as pd
from datetime import date, timedelta


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
TRAIN_DIR = DATA_DIR / "train"
VAL_DIR = DATA_DIR / "validation"
TEST_DIR = DATA_DIR / "test"
PROCESSED_DIR = DATA_DIR / "processed"


# Definition of realistic multi-cuisine kitchens and dishes
KITCHEN_CATALOG = [
    {
        "kitchen_id": 1,
        "cuisine": "Italian Bistro",
        "dishes": [
            {"id": 1, "name": "Margherita Pizza", "category": "Main Course", "base_price": 14.50, "base_volume": 38},
            {"id": 2, "name": "Pasta Carbonara", "category": "Main Course", "base_price": 16.00, "base_volume": 32},
            {"id": 3, "name": "Lasagna Classica", "category": "Main Course", "base_price": 17.50, "base_volume": 28},
            {"id": 4, "name": "Bruschetta Pomodoro", "category": "Starter", "base_price": 8.50, "base_volume": 25},
            {"id": 5, "name": "Tiramisu della Casa", "category": "Dessert", "base_price": 7.50, "base_volume": 22},
        ]
    },
    {
        "kitchen_id": 2,
        "cuisine": "Indian Royal Kitchen",
        "dishes": [
            {"id": 6, "name": "Chicken Dum Biryani", "category": "Main Course", "base_price": 16.50, "base_volume": 45},
            {"id": 7, "name": "Paneer Butter Masala", "category": "Main Course", "base_price": 14.00, "base_volume": 35},
            {"id": 8, "name": "Dal Makhani", "category": "Main Course", "base_price": 12.50, "base_volume": 30},
            {"id": 9, "name": "Tandoori Garlic Naan", "category": "Bread", "base_price": 4.50, "base_volume": 55},
            {"id": 10, "name": "Vegetable Samosa", "category": "Starter", "base_price": 6.50, "base_volume": 36},
        ]
    },
    {
        "kitchen_id": 3,
        "cuisine": "Gourmet American Cafe",
        "dishes": [
            {"id": 11, "name": "Signature Smash Burger", "category": "Main Course", "base_price": 15.00, "base_volume": 42},
            {"id": 12, "name": "Crispy Chicken Sandwich", "category": "Main Course", "base_price": 13.50, "base_volume": 34},
            {"id": 13, "name": "Truffle Fries", "category": "Starter", "base_price": 7.00, "base_volume": 40},
            {"id": 14, "name": "Caesar Salad with Grilled Chicken", "category": "Main Course", "base_price": 12.00, "base_volume": 24},
            {"id": 15, "name": "Cold Brew Iced Coffee", "category": "Beverage", "base_price": 5.50, "base_volume": 48},
        ]
    },
    {
        "kitchen_id": 4,
        "cuisine": "Pan-Asian Wok Bar",
        "dishes": [
            {"id": 16, "name": "Pad Thai Noodles", "category": "Main Course", "base_price": 15.50, "base_volume": 36},
            {"id": 17, "name": "Egg Fried Rice", "category": "Main Course", "base_price": 11.50, "base_volume": 38},
            {"id": 18, "name": "Steamed Chicken Dim Sum", "category": "Starter", "base_price": 9.50, "base_volume": 30},
            {"id": 19, "name": "Tom Yum Spicy Soup", "category": "Starter", "base_price": 8.50, "base_volume": 20},
            {"id": 20, "name": "Mango Sticky Rice", "category": "Dessert", "base_price": 7.00, "base_volume": 18},
        ]
    }
]


def generate_demand_dataset(start_date=date(2024, 1, 1), days=730, seed=42):
    """
    Generate realistic multi-kitchen time series sales data across 730 days (2 years).
    """
    np.random.seed(seed)
    records = []

    # Day-of-week demand multipliers (0=Mon, 6=Sun)
    dow_multipliers = {
        0: 0.88,  # Monday (slow)
        1: 0.92,  # Tuesday (slow)
        2: 0.98,  # Wednesday (moderate)
        3: 1.02,  # Thursday (growing)
        4: 1.25,  # Friday (dinner rush)
        5: 1.45,  # Saturday (peak rush)
        6: 1.35,  # Sunday (family rush)
    }

    # Month seasonality multipliers (1=Jan, 12=Dec)
    month_multipliers = {
        1: 0.94, 2: 0.96, 3: 1.00, 4: 1.02, 5: 1.05, 6: 1.08,
        7: 1.10, 8: 1.06, 9: 1.02, 10: 1.04, 11: 1.08, 12: 1.22  # Holiday surge in Dec
    }

    # Weather generator probabilities
    weather_types = ["Clear", "Rainy", "Cold", "Extreme"]
    weather_weights = [0.70, 0.18, 0.08, 0.04]

    for k_info in KITCHEN_CATALOG:
        k_id = k_info["kitchen_id"]

        for dish in k_info["dishes"]:
            dish_id = dish["id"]
            dish_name = dish["name"]
            category = dish["category"]
            base_price = dish["base_price"]
            base_vol = dish["base_volume"]

            # Initialize autoregressive tracking history
            prev_sales = base_vol
            recent_sales_window = [base_vol] * 7

            for d_idx in range(days):
                current_date = start_date + timedelta(days=d_idx)
                dow = current_date.weekday()
                m = current_date.month
                is_weekend = 1 if dow in (5, 6) else 0

                # Weather condition of the day
                weather = np.random.choice(weather_types, p=weather_weights)
                weather_mult = 1.0
                if weather == "Rainy":
                    weather_mult = 1.08 if category in ["Main Course", "Starter"] else 0.95
                elif weather == "Cold":
                    weather_mult = 1.12 if category == "Main Course" else 0.90
                elif weather == "Extreme":
                    weather_mult = 0.75  # Severe drop in dine-in/takeout

                # Promotion assignment (roughly 10% of days)
                promo = 1 if (np.random.rand() < 0.10 and not is_weekend) else 0
                promo_mult = 1.20 if promo else 1.00
                selling_price = round(base_price * (0.85 if promo else 1.00), 2)

                # Special holiday/edge-case surge spikes
                holiday_spike = 1.0
                if (m == 12 and current_date.day in [24, 25, 31]) or (m == 2 and current_date.day == 14) or (m == 11 and current_date.day == 28):
                    holiday_spike = 1.40

                # Autoregressive momentum + structural factors
                structural_target = (
                    base_vol
                    * dow_multipliers[dow]
                    * month_multipliers[m]
                    * weather_mult
                    * promo_mult
                    * holiday_spike
                )

                rolling_7_avg = float(np.mean(recent_sales_window))

                # Expected demand combination: 40% structural, 35% lag-1, 25% rolling-7
                expected_qty = (
                    0.40 * structural_target
                    + 0.35 * prev_sales
                    + 0.25 * rolling_7_avg
                )

                # Add realistic Poisson/normal stochastic variance
                noise = np.random.normal(0, max(1.2, expected_qty * 0.08))
                actual_qty = int(np.clip(np.round(expected_qty + noise), 0, None))

                revenue = round(actual_qty * selling_price, 2)

                record = {
                    "date": current_date.isoformat(),
                    "kitchen_id": k_id,
                    "menu_item_id": dish_id,
                    "dish_name": dish_name,
                    "category": category,
                    "base_price": base_price,
                    "selling_price": selling_price,
                    "day_of_week": dow,
                    "month": m,
                    "is_weekend": is_weekend,
                    "promotion_active": promo,
                    "weather_condition": weather,
                    "previous_sales": round(float(prev_sales), 1),
                    "rolling_7_day_avg": round(float(rolling_7_avg), 1),
                    "quantity_sold": actual_qty,
                    "revenue": revenue
                }
                records.append(record)

                # Update history for next iteration
                prev_sales = actual_qty
                recent_sales_window.pop(0)
                recent_sales_window.append(actual_qty)

    df = pd.DataFrame(records)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["kitchen_id", "menu_item_id", "date"]).reset_index(drop=True)
    return df


def save_and_split_dataset(df):
    """
    Chronological temporal splitting:
    - Train: 70% earliest dates
    - Validation: 15% middle dates
    - Test: 15% unseen future dates
    """
    for d in [RAW_DIR, PROCESSED_DIR, TRAIN_DIR, VAL_DIR, TEST_DIR]:
        d.mkdir(parents=True, exist_ok=True)

    # 1. Save Full Raw Dataset
    raw_path = RAW_DIR / "kitchen_demand_dataset.csv"
    df.to_csv(raw_path, index=False)
    print(f"Saved complete raw dataset: {raw_path} ({len(df)} rows)")

    # 2. Chronological Split by Date Quantiles
    unique_dates = sorted(df["date"].unique())
    n_dates = len(unique_dates)

    train_cutoff_idx = int(n_dates * 0.70)
    val_cutoff_idx = int(n_dates * 0.85)

    train_end_date = unique_dates[train_cutoff_idx]
    val_end_date = unique_dates[val_cutoff_idx]

    train_mask = df["date"] <= train_end_date
    val_mask = (df["date"] > train_end_date) & (df["date"] <= val_end_date)
    test_mask = df["date"] > val_end_date

    train_df = df[train_mask].copy()
    val_df = df[val_mask].copy()
    test_df = df[test_mask].copy()

    # Save to dedicated folders
    train_df.to_csv(TRAIN_DIR / "train.csv", index=False)
    val_df.to_csv(VAL_DIR / "val.csv", index=False)
    test_df.to_csv(TEST_DIR / "test.csv", index=False)

    print(f"Train split:      {len(train_df)} rows ({train_df['date'].min().date()} to {train_df['date'].max().date()})")
    print(f"Validation split: {len(val_df)} rows ({val_df['date'].min().date()} to {val_df['date'].max().date()})")
    print(f"Test split:       {len(test_df)} rows ({test_df['date'].min().date()} to {test_df['date'].max().date()})")

    return train_df, val_df, test_df


if __name__ == "__main__":
    print("Generating fresh commercial kitchen demand dataset...")
    dataset = generate_demand_dataset()
    save_and_split_dataset(dataset)
    print("Dataset generation and chronological partitioning completed successfully.")

