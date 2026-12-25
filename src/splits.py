"""Fixed stratified 70/15/15 split by borrower ID with saved seed and ID list."""

import json
import pandas as pd
from sklearn.model_selection import train_test_split

from src.config import DATA_PROCESSED_DIR, ID_COL, SEED, TARGET_COL
from src.data_audit import load_raw_dataframe


def create_borrower_splits(df: pd.DataFrame | None = None, seed: int = SEED) -> dict:
    """Create deterministic stratified 70/15/15 split by borrower ID."""
    if df is None:
        df = load_raw_dataframe()

    ids = df[ID_COL].values
    y = df[TARGET_COL].values

    # First split: 70% train, 30% temp
    train_ids, temp_ids, _, temp_y = train_test_split(
        ids, y, test_size=0.30, random_state=seed, stratify=y
    )
    # Second split: 50% of 30% -> 15% val, 15% test
    val_ids, test_ids = train_test_split(
        temp_ids, test_size=0.50, random_state=seed, stratify=temp_y
    )

    split_data = {
        "seed": seed,
        "counts": {
            "train": len(train_ids),
            "val": len(val_ids),
            "test": len(test_ids),
        },
        "train_ids": sorted(int(x) for x in train_ids),
        "val_ids": sorted(int(x) for x in val_ids),
        "test_ids": sorted(int(x) for x in test_ids),
    }

    DATA_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DATA_PROCESSED_DIR / "split_ids.json"
    out_path.write_text(json.dumps(split_data, indent=2), encoding="utf-8")
    return split_data


def load_splits() -> dict:
    """Load saved borrower splits from disk."""
    path = DATA_PROCESSED_DIR / "split_ids.json"
    if not path.exists():
        return create_borrower_splits()
    return json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    splits = create_borrower_splits()
    print(f"Splits created (seed={splits['seed']}): {splits['counts']}")
