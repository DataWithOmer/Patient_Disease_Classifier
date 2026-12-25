import tempfile
import unittest
from pathlib import Path

import pandas as pd

from utils.preprocess import load_and_preprocess


class PreprocessingTests(unittest.TestCase):
    def test_duplicates_and_conflicting_patterns_are_removed(self):
        rows = [
            {"Disease": "Alpha", "Symptom_1": " headache ", "Symptom_2": ""},
            {"Disease": "Alpha", "Symptom_1": "headache", "Symptom_2": ""},
            {"Disease": "Alpha", "Symptom_1": "fever", "Symptom_2": ""},
            {"Disease": "Beta", "Symptom_1": "cough", "Symptom_2": ""},
            {"Disease": "Beta", "Symptom_1": "sore throat", "Symptom_2": ""},
            # Same symptom pattern, contradictory label: both rows must be excluded.
            {"Disease": "Beta", "Symptom_1": "headache", "Symptom_2": ""},
        ]

        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "sample.csv"
            pd.DataFrame(rows).to_csv(csv_path, index=False)

            X, y, symptoms, diagnostics = load_and_preprocess(
                csv_path, return_diagnostics=True
            )

        self.assertEqual(len(X), 3)
        self.assertEqual(len(y), 3)
        self.assertEqual(diagnostics["duplicate_rows_removed"], 1)
        self.assertEqual(diagnostics["ambiguous_patterns_removed"], 1)
        self.assertEqual(diagnostics["ambiguous_rows_removed"], 2)
        self.assertEqual(set(y), {"Alpha", "Beta"})
        self.assertEqual(symptoms, ["cough", "fever", "headache", "sore throat"])

    def test_default_return_signature_is_preserved(self):
        rows = [
            {"Disease": "Alpha", "Symptom_1": "headache"},
            {"Disease": "Alpha", "Symptom_1": "fever"},
            {"Disease": "Beta", "Symptom_1": "cough"},
            {"Disease": "Beta", "Symptom_1": "nausea"},
        ]

        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "sample.csv"
            pd.DataFrame(rows).to_csv(csv_path, index=False)
            result = load_and_preprocess(csv_path)

        self.assertEqual(len(result), 3)
        self.assertEqual(result[0].shape[0], 4)


if __name__ == "__main__":
    unittest.main()
