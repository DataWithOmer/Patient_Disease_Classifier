from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    pairwise_distances,
)
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier

from utils.preprocess import (
    DISEASE_COLUMN,
    _clean_dataset_frame,
    _rows_to_feature_matrix,
    encode_user_symptoms,
    load_and_preprocess,
)


RANDOM_STATE = 42
TEST_SIZE = 0.20
CV_FOLDS = 5
EXTERNAL_DATASET_PATH = Path("data/external_validation.csv")


def _build_models():
    return {
        "Quick Check (Naive Bayes)": GaussianNB(),
        "Balanced Analysis (KNN)": KNeighborsClassifier(n_neighbors=5),
        "Deep Analysis (Random Forest)": RandomForestClassifier(
            n_estimators=100,
            random_state=RANDOM_STATE,
        ),
    }


def _stratified_holdout_split(X, y):
    """
    Make a class-aware holdout split. A class with one unique pattern remains
    in training and is explicitly listed as not independently testable.
    """
    class_counts = y.value_counts()
    if class_counts.min() >= 2:
        split = train_test_split(
            X,
            y,
            test_size=TEST_SIZE,
            random_state=RANDOM_STATE,
            stratify=y,
        )
        return split, []

    rng = np.random.RandomState(RANDOM_STATE)
    train_indices, test_indices = [], []
    untestable_classes = []

    for label in sorted(class_counts.index):
        indices = np.flatnonzero(y.to_numpy() == label)
        rng.shuffle(indices)

        if len(indices) == 1:
            train_indices.extend(indices.tolist())
            untestable_classes.append(str(label))
            continue

        test_count = max(1, int(round(len(indices) * TEST_SIZE)))
        test_count = min(test_count, len(indices) - 1)
        test_indices.extend(indices[:test_count].tolist())
        train_indices.extend(indices[test_count:].tolist())

    if not test_indices:
        raise ValueError(
            "A holdout evaluation is not possible because every disease has "
            "only one unique symptom pattern after cleaning."
        )

    return (
        X.iloc[train_indices].reset_index(drop=True),
        X.iloc[test_indices].reset_index(drop=True),
        y.iloc[train_indices].reset_index(drop=True),
        y.iloc[test_indices].reset_index(drop=True),
    ), untestable_classes


# Deduplicate and resolve conflicting labels before creating either partition.
X, y, all_symptoms, data_diagnostics = load_and_preprocess(
    return_diagnostics=True
)
((X_train, X_test, y_train, y_test), holdout_untestable_classes) = (
    _stratified_holdout_split(X, y)
)

# Production inference models are fitted only on the training partition.
models = _build_models()
for model_instance in models.values():
    model_instance.fit(X_train, y_train)


def _calculate_metrics(model_instance, X_eval, y_eval, labels):
    predictions = model_instance.predict(X_eval)
    report = classification_report(
        y_eval,
        predictions,
        labels=labels,
        output_dict=True,
        zero_division=0,
    )
    return {
        "accuracy": float(accuracy_score(y_eval, predictions)),
        "precision_macro": float(
            precision_score(y_eval, predictions, average="macro", zero_division=0)
        ),
        "recall_macro": float(
            recall_score(y_eval, predictions, average="macro", zero_division=0)
        ),
        "f1_macro": float(
            f1_score(y_eval, predictions, average="macro", zero_division=0)
        ),
        "classification_report": report,
        "confusion_matrix": confusion_matrix(
            y_eval, predictions, labels=labels
        ).tolist(),
    }


def _cross_validation_metrics(model_instance):
    """Run stratified CV on training data only; keep holdout data untouched."""
    class_counts = y_train.value_counts()
    minimum_class_count = int(class_counts.min())

    if minimum_class_count < 2:
        return {
            "available": False,
            "reason": (
                "Cross-validation requires at least two training examples "
                "for every disease class."
            ),
        }

    folds = min(CV_FOLDS, minimum_class_count)
    splitter = StratifiedKFold(
        n_splits=folds,
        shuffle=True,
        random_state=RANDOM_STATE,
    )
    estimator = clone(model_instance)

    # Keep KNN valid even when a small fold has fewer than five training rows.
    if isinstance(estimator, KNeighborsClassifier):
        smallest_fold_training_size = len(X_train) - int(
            np.ceil(len(X_train) / folds)
        )
        estimator.set_params(
            n_neighbors=max(1, min(5, smallest_fold_training_size))
        )

    scoring = {
        "accuracy": "accuracy",
        "precision_macro": "precision_macro",
        "recall_macro": "recall_macro",
        "f1_macro": "f1_macro",
    }
    results = cross_validate(
        estimator,
        X_train,
        y_train,
        cv=splitter,
        scoring=scoring,
        error_score="raise",
        n_jobs=None,
    )

    summary = {"available": True, "folds": int(folds)}
    for metric in scoring:
        values = results[f"test_{metric}"]
        summary[metric] = {
            "mean": float(np.mean(values)),
            "std": float(np.std(values, ddof=1)) if folds > 1 else 0.0,
            "scores": [float(value) for value in values],
        }
    return summary


def _drop_external_conflicts(external_X, external_y):
    pattern_labels = {}
    for row, label in zip(
        external_X.itertuples(index=False, name=None), external_y
    ):
        pattern_labels.setdefault(tuple(row), set()).add(label)

    ambiguous = {
        pattern for pattern, labels in pattern_labels.items()
        if len(labels) > 1
    }
    if not ambiguous:
        return (
            external_X.reset_index(drop=True),
            external_y.reset_index(drop=True),
            0,
            0,
        )

    keep = [
        tuple(row) not in ambiguous
        for row in external_X.itertuples(index=False, name=None)
    ]
    removed = int((~np.asarray(keep, dtype=bool)).sum())
    return (
        external_X.loc[keep].reset_index(drop=True),
        external_y.loc[keep].reset_index(drop=True),
        len(ambiguous),
        removed,
    )


def _prepare_external_dataset(path):
    external_df = pd.read_csv(path)
    external_df, symptom_cols = _clean_dataset_frame(external_df)

    external_symptoms = {
        value
        for value in external_df[symptom_cols].to_numpy().ravel()
        if pd.notna(value) and value and value.lower() not in {"none", "nan"}
    }
    unknown_symptoms = sorted(external_symptoms - set(all_symptoms))
    if unknown_symptoms:
        raise ValueError(
            "External validation data contains symptoms absent from the "
            f"training vocabulary: {', '.join(unknown_symptoms[:10])}"
        )

    external_X = _rows_to_feature_matrix(
        external_df, symptom_cols, all_symptoms
    )
    external_y = external_df[DISEASE_COLUMN].astype(str).reset_index(drop=True)

    combined = external_X.copy()
    combined[DISEASE_COLUMN] = external_y
    combined = combined.drop_duplicates(
        subset=[*all_symptoms, DISEASE_COLUMN]
    ).reset_index(drop=True)
    external_y = combined.pop(DISEASE_COLUMN).astype(str)
    external_X = combined.astype(np.uint8)

    external_X, external_y, ambiguous_patterns, ambiguous_rows = (
        _drop_external_conflicts(external_X, external_y)
    )
    if external_X.empty:
        raise ValueError("No unambiguous external records remain after cleaning.")

    return external_X, external_y, {
        "rows": int(len(external_X)),
        "ambiguous_patterns_removed": int(ambiguous_patterns),
        "ambiguous_rows_removed": int(ambiguous_rows),
        "unknown_disease_labels": sorted(set(external_y) - set(y_train)),
    }


def _evaluate_external_dataset():
    if not EXTERNAL_DATASET_PATH.exists():
        return {
            "available": False,
            "reason": (
                "No independent dataset is present. Add a separately sourced "
                "CSV at data/external_validation.csv to enable this evaluation."
            ),
        }

    external_X, external_y, diagnostics = _prepare_external_dataset(
        EXTERNAL_DATASET_PATH
    )

    # Guard against accidental overlap with the training data. Exact
    # feature/label matches anywhere in the source dataset are not independent
    # external observations.
    source_dataset_pairs = {
        (tuple(row), label)
        for row, label in zip(
            X.itertuples(index=False, name=None), y
        )
    }
    external_pairs = [
        (tuple(row), label)
        for row, label in zip(
            external_X.itertuples(index=False, name=None), external_y
        )
    ]
    overlap_mask = [
        pair not in source_dataset_pairs for pair in external_pairs
    ]
    overlapping_rows = int((~np.asarray(overlap_mask, dtype=bool)).sum())
    external_X = external_X.loc[overlap_mask].reset_index(drop=True)
    external_y = external_y.loc[overlap_mask].reset_index(drop=True)
    diagnostics["training_overlap_rows_removed"] = overlapping_rows

    if external_X.empty:
        return {
            "available": False,
            "reason": (
                "All external records overlap the training data; "
                "no independent records remain after overlap removal."
            ),
            "diagnostics": diagnostics,
        }

    results = {}

    for name, model_instance in models.items():
        known_mask = external_y.isin(model_instance.classes_)
        if not known_mask.any():
            results[name] = {
                "available": False,
                "reason": "No external labels overlap the trained model classes.",
            }
            continue

        results[name] = {
            "available": True,
            "metrics": _calculate_metrics(
                model_instance,
                external_X.loc[known_mask],
                external_y.loc[known_mask],
                labels=list(model_instance.classes_),
            ),
            "evaluated_rows": int(known_mask.sum()),
            "unseen_label_rows": int((~known_mask).sum()),
        }

    return {
        "available": True,
        "diagnostics": diagnostics,
        "models": results,
    }


# Measure how closely holdout patterns resemble training patterns.
# This is diagnostic only; it does not replace independent external validation.
_similarity_matrix = 1.0 - pairwise_distances(
    X_test.to_numpy(dtype=np.uint8),
    X_train.to_numpy(dtype=np.uint8),
    metric="jaccard",
)
_similarity_matrix = np.nan_to_num(_similarity_matrix, nan=0.0)
_nearest_train_similarity = _similarity_matrix.max(axis=1)
similarity_diagnostics = {
    "mean_nearest_training_similarity": float(_nearest_train_similarity.mean()),
    "max_nearest_training_similarity": float(_nearest_train_similarity.max()),
    "holdout_rows_at_or_above_0_80_similarity": int(
        (_nearest_train_similarity >= 0.80).sum()
    ),
    "similarity_metric": "Jaccard similarity over binary symptom features",
}


model_evaluation = {
    name: {
        "holdout": _calculate_metrics(
            model_instance,
            X_test,
            y_test,
            labels=list(model_instance.classes_),
        ),
        "cross_validation": _cross_validation_metrics(model_instance),
    }
    for name, model_instance in models.items()
}
external_evaluation = _evaluate_external_dataset()

# Preserve the existing names for pages that use these model objects.
rf_model = models["Deep Analysis (Random Forest)"]
knn_model = models["Balanced Analysis (KNN)"]
nb_model = models["Quick Check (Naive Bayes)"]


def predict_disease(user_symptoms, mode):
    input_vector = np.asarray(
        encode_user_symptoms(user_symptoms, all_symptoms)
    ).reshape(1, -1)

    if mode == "Quick Check":
        selected_model = nb_model
    elif mode == "Balanced Analysis":
        selected_model = knn_model
    else:
        selected_model = rf_model

    prediction = selected_model.predict(input_vector)[0]
    probabilities = selected_model.predict_proba(input_vector)[0]
    disease_probabilities = dict(zip(selected_model.classes_, probabilities))
    top_three = sorted(
        disease_probabilities.items(),
        key=lambda item: item[1],
        reverse=True,
    )[:3]

    return prediction, top_three


def get_symptom_importance(user_symptoms):
    input_vector = encode_user_symptoms(user_symptoms, all_symptoms)
    importances = rf_model.feature_importances_

    scores = {
        symptom: round(float(importances[index]) * 100, 4)
        for index, symptom in enumerate(all_symptoms)
        if input_vector[index] == 1
    }
    return dict(sorted(scores.items(), key=lambda item: item[1], reverse=True))


def get_model_accuracies():
    """Backward-compatible holdout accuracy values on a percentage scale."""
    return {
        name: round(result["holdout"]["accuracy"] * 100, 2)
        for name, result in model_evaluation.items()
    }


def get_model_evaluation():
    return {
        "data": data_diagnostics,
        "holdout_rows": int(len(X_test)),
        "holdout_untestable_classes": holdout_untestable_classes,
        "validation_scope": (
            "Cross-validation and holdout evaluation use partitions of the same "
            "curated source dataset. They are pattern-level internal evaluations, "
            "not independent clinical validation on newly collected patients."
        ),
        "similarity": similarity_diagnostics,
        "models": model_evaluation,
        "external": external_evaluation,
        "labels": sorted(str(label) for label in y.unique()),
    }
