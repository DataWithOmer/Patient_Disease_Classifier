from pathlib import Path

import numpy as np
import pandas as pd


DEFAULT_DATASET_PATH = Path("data/dataset.csv")
DISEASE_COLUMN = "Disease"
SYMPTOM_PREFIX = "Symptom"


def _clean_dataset_frame(df):
    """Normalize column names, labels, and symptom values consistently."""
    df = df.copy()
    df.columns = df.columns.astype(str).str.strip()

    if DISEASE_COLUMN not in df.columns:
        raise ValueError(f"Dataset must contain a '{DISEASE_COLUMN}' column.")

    symptom_cols = [
        column for column in df.columns
        if column.startswith(SYMPTOM_PREFIX)
    ]
    if not symptom_cols:
        raise ValueError("Dataset must contain at least one Symptom column.")

    for column in [DISEASE_COLUMN, *symptom_cols]:
        df[column] = df[column].astype("string").str.strip()

    df[DISEASE_COLUMN] = df[DISEASE_COLUMN].replace("", pd.NA)
    df = df.dropna(subset=[DISEASE_COLUMN]).copy()

    for column in symptom_cols:
        df[column] = df[column].fillna("").str.strip()

    return df, symptom_cols


def _rows_to_feature_matrix(df, symptom_cols, all_symptoms):
    """Create a binary feature matrix using a fixed symptom vocabulary."""
    symptom_index = {
        symptom: index for index, symptom in enumerate(all_symptoms)
    }
    rows = []

    for values in df[symptom_cols].itertuples(index=False, name=None):
        row = np.zeros(len(all_symptoms), dtype=np.uint8)
        for value in values:
            symptom = str(value).strip()
            if symptom and symptom.lower() not in {"none", "nan"}:
                index = symptom_index.get(symptom)
                if index is not None:
                    row[index] = 1
        rows.append(row)

    return pd.DataFrame(rows, columns=all_symptoms, dtype=np.uint8)


def _remove_ambiguous_patterns(X, y):
    """Exclude symptom combinations mapped to more than one disease."""
    pattern_labels = {}
    for row, label in zip(X.itertuples(index=False, name=None), y):
        pattern_labels.setdefault(tuple(row), set()).add(label)

    ambiguous_patterns = {
        pattern for pattern, labels in pattern_labels.items()
        if len(labels) > 1
    }
    if not ambiguous_patterns:
        return X.reset_index(drop=True), y.reset_index(drop=True), 0, 0

    keep_mask = [
        tuple(row) not in ambiguous_patterns
        for row in X.itertuples(index=False, name=None)
    ]
    removed_rows = int((~np.asarray(keep_mask, dtype=bool)).sum())

    return (
        X.loc[keep_mask].reset_index(drop=True),
        y.loc[keep_mask].reset_index(drop=True),
        len(ambiguous_patterns),
        removed_rows,
    )


def load_and_preprocess(dataset_path=DEFAULT_DATASET_PATH, return_diagnostics=False):
    """
    Encode symptom records, remove exact duplicate feature/label rows, and
    exclude symptom patterns associated with conflicting disease labels.

    The default return signature remains (X, y, all_symptoms) for compatibility.
    """
    df = pd.read_csv(dataset_path)
    df, symptom_cols = _clean_dataset_frame(df)

    all_symptoms = sorted({
        value
        for value in df[symptom_cols].to_numpy().ravel()
        if pd.notna(value) and value and value.lower() not in {"none", "nan"}
    })

    X = _rows_to_feature_matrix(df, symptom_cols, all_symptoms)
    y = df[DISEASE_COLUMN].astype(str).reset_index(drop=True)

    combined = X.copy()
    combined[DISEASE_COLUMN] = y
    original_rows = len(combined)
    combined = combined.drop_duplicates(
        subset=[*all_symptoms, DISEASE_COLUMN]
    ).reset_index(drop=True)

    duplicate_rows_removed = original_rows - len(combined)
    y_unique = combined.pop(DISEASE_COLUMN).astype(str)
    X_unique = combined.astype(np.uint8)

    X_clean, y_clean, ambiguous_patterns, ambiguous_rows_removed = (
        _remove_ambiguous_patterns(X_unique, y_unique)
    )

    diagnostics = {
        "original_rows": int(original_rows),
        "duplicate_rows_removed": int(duplicate_rows_removed),
        "ambiguous_patterns_removed": int(ambiguous_patterns),
        "ambiguous_rows_removed": int(ambiguous_rows_removed),
        "clean_rows": int(len(X_clean)),
        "unique_symptom_patterns": int(len(X_clean)),
        "disease_count": int(y_clean.nunique()),
        "symptom_count": int(len(all_symptoms)),
    }

    if X_clean.empty:
        raise ValueError(
            "No unambiguous records remain after duplicate and label-conflict cleaning."
        )

    if return_diagnostics:
        return X_clean, y_clean, all_symptoms, diagnostics
    return X_clean, y_clean, all_symptoms


def encode_user_symptoms(user_symptoms, all_symptoms):
    """Convert selected symptoms into the model's binary feature order."""
    selected = set(user_symptoms)
    return [1 if symptom in selected else 0 for symptom in all_symptoms]


def load_precautions():
    df = pd.read_csv("data/symptom_precaution.csv")
    df.columns = df.columns.str.strip()

    for column in df.columns:
        if pd.api.types.is_string_dtype(df[column]):
            df[column] = df[column].astype("string").str.strip()

    precautions = {}
    for _, row in df.iterrows():
        disease = row["Disease"]
        values = [
            row[column]
            for column in df.columns
            if column.startswith("Precaution") and pd.notna(row[column])
        ]
        precautions[disease] = values

    return precautions
