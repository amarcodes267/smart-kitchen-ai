from pathlib import Path
import pandas as pd
from typing import Tuple, List

try:
    from .feature_config import get_feature_columns
except ImportError:
    from feature_config import get_feature_columns


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
RAW_PATH = DATA_DIR / "raw" / "kitchen_demand_dataset.csv"
TRAIN_PATH = DATA_DIR / "train" / "train.csv"
VAL_PATH = DATA_DIR / "validation" / "val.csv"
TEST_PATH = DATA_DIR / "test" / "test.csv"
PROCESSED_DIR = DATA_DIR / "processed"


class KitchenDataPreprocessor:
    """
    Standardized Preprocessor for Commercial Kitchen Demand Forecasting.
    Ensures zero data leakage by extracting canonical features without lookahead.
    """

    def __init__(self, feature_cols: List[str] = None):
        self.feature_cols = feature_cols or get_feature_columns()

    def process_dataframe(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series]:
        df = df.copy()

        # Ensure date format
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"])
            df["day_of_week"] = df["date"].dt.dayofweek
            df["month"] = df["date"].dt.month

        # Validate presence of required features
        for col in self.feature_cols:
            if col not in df.columns:
                raise ValueError(f"Required feature '{col}' missing from dataset.")

        X = df[self.feature_cols].copy()
        y = df["quantity_sold"].copy() if "quantity_sold" in df.columns else None

        return X, y


def preprocess_data():
    """
    Load partitioned datasets and return canonical feature arrays.
    """
    preprocessor = KitchenDataPreprocessor()

    if not TRAIN_PATH.exists() or not TEST_PATH.exists():
        # Fall back to raw dataset if splits are not yet partitioned
        if not RAW_PATH.exists():
            raise FileNotFoundError(f"Dataset not found at {RAW_PATH}")
        df = pd.read_csv(RAW_PATH)
        X, y = preprocessor.process_dataframe(df)
        X["date"] = pd.to_datetime(df["date"])
        return X, y, preprocessor.feature_cols

    train_df = pd.read_csv(TRAIN_PATH)
    val_df = pd.read_csv(VAL_PATH) if VAL_PATH.exists() else None
    test_df = pd.read_csv(TEST_PATH)

    X_train, y_train = preprocessor.process_dataframe(train_df)
    X_val, y_val = preprocessor.process_dataframe(val_df) if val_df is not None else (None, None)
    X_test, y_test = preprocessor.process_dataframe(test_df)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    export_processed = X_train.copy()
    export_processed["quantity_sold"] = y_train
    export_processed.to_csv(PROCESSED_DIR / "training_data.csv", index=False)

    return X_train, y_train, X_val, y_val, X_test, y_test, preprocessor.feature_cols


if __name__ == "__main__":
    print("Preprocessing datasets and generating data/processed/training_data.csv...")
    X_train, y_train, X_val, y_val, X_test, y_test, cols = preprocess_data()
    print(f"Preprocessed successfully. Features: {cols}. Train shape: {X_train.shape}")
