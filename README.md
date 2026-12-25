<div align="center">

<img src="assets/Logo.png" alt="MediScan logo" width="180"/>

# MediScan — Patient Disease Classifier

**Select your symptoms, get an ML-powered disease prediction with a full visual health report — plus an AI health assistant for follow-up questions.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-app-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-ML-F7931E?logo=scikit-learn&logoColor=white)](https://scikit-learn.org/)
[![Groq](https://img.shields.io/badge/LLM-Llama%203.1%20via%20Groq-0D9488)](https://groq.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[![Stars](https://img.shields.io/github/stars/DataWithOmer/Patient_Disease_Classifier?style=social)](https://github.com/DataWithOmer/Patient_Disease_Classifier/stargazers)
[![Forks](https://img.shields.io/github/forks/DataWithOmer/Patient_Disease_Classifier?style=social)](https://github.com/DataWithOmer/Patient_Disease_Classifier/network/members)
[![Issues](https://img.shields.io/github/issues/DataWithOmer/Patient_Disease_Classifier)](https://github.com/DataWithOmer/Patient_Disease_Classifier/issues)
[![Last commit](https://img.shields.io/github/last-commit/DataWithOmer/Patient_Disease_Classifier)](https://github.com/DataWithOmer/Patient_Disease_Classifier/commits/main)

[Features](#features) · [How it works](#how-it-works) · [Quick start](#quick-start) · [Configuration](#configuration) · [Project structure](#project-structure) · [Limitations](#limitations--known-issues) · [Roadmap](#roadmap) · [Contributing](#contributing)

</div>

> [!WARNING]
> **MediScan is an educational and portfolio project. It is not a medical device and must not be used for diagnosis or treatment decisions.** Always consult a qualified healthcare professional.

---

## Table of contents

- [Overview](#overview)
- [Features](#features)
- [How it works](#how-it-works)
- [Tech stack](#tech-stack)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Usage](#usage)
- [Project structure](#project-structure)
- [Dataset](#dataset)
- [Model performance](#model-performance)
- [Limitations & known issues](#limitations--known-issues)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)
- [Author](#author)

---

## Overview

MediScan turns a list of symptoms into a ranked disease prediction. A user picks the symptoms they are experiencing, chooses one of three analysis modes (each backed by a different scikit-learn classifier), and receives:

- the most likely condition and a ranked model output (not a calibrated clinical probability),
- a severity level, a recommended next step and a low/medium/high risk breakdown,
- precautions for the predicted condition,
- interactive Plotly charts explaining the result.

A separate **Health Assistant** page answers free-form health questions using Llama 3.1 through the Groq API.

<!--
  SCREENSHOTS — add images to assets/screenshots/ and uncomment:

<p align="center">
  <img src="assets/screenshots/overview.png" width="48%" alt="Overview page"/>
  <img src="assets/screenshots/predictor.png" width="48%" alt="Disease predictor"/>
</p>
<p align="center">
  <img src="assets/screenshots/results.png" width="48%" alt="Results report"/>
  <img src="assets/screenshots/assistant.png" width="48%" alt="Health assistant"/>
</p>
-->

## Features

| Feature | Details |
|---|---|
| **Symptom-based prediction** | Searchable multi-select over 131 symptoms; predicts one of 41 diseases. |
| **Three analysis modes** | **Quick Check** (Naive Bayes), **Balanced Analysis** (KNN, k=5), **Deep Analysis** (Random Forest, 100 trees). |
| **Visual health report** | Model-score gauge, top-3 class-score bars and a symptom-importance radar chart. |
| **Severity & risk breakdown** | Severity label per disease, a recommended next step, and model scores grouped by the predicted conditions' severity labels. |
| **Precautions** | Per-disease precautions loaded from `data/symptom_precaution.csv`. |
| **AI Health Assistant** | Llama 3.1 (8B) via Groq, system-prompted to stay on health topics and append a medical disclaimer. |
| **Model Insights page** | Plain-English explanation of each algorithm, cross-validation and holdout metrics, data-cleaning diagnostics, and similarity checks. |
| **Custom UI** | Responsive Streamlit layout with custom navigation, cards and animations. |

## How it works

```mermaid
flowchart LR
    A[data/dataset.csv] --> B[Preprocessing<br/>strip, fill NaN, binary encode]
    B --> C[80/20 train-test split]
    C --> D1[Naive Bayes]
    C --> D2[KNN, k=5]
    C --> D3[Random Forest, 100 trees]
    E[User selects symptoms] --> F[Encode to 131-dim binary vector]
    F --> G{Analysis mode}
    G --> D1
    G --> D2
    G --> D3
    D1 & D2 & D3 --> H[Prediction + class probabilities]
    H --> I[Top-3 diseases, confidence,<br/>severity, precautions, charts]
```

1. **Preprocessing** (`utils/preprocess.py`) strips whitespace, fills empty symptom slots and one-hot encodes every symptom into a binary column.
2. **Training** (`model.py`) fits all three models once at startup on an 80/20 split (`random_state=42`).
3. **Inference** encodes the user's symptoms into the same binary format, runs the selected model and returns the top-3 classes with the estimator's uncalibrated class scores.
4. **Explainability**: the radar chart shows the Random Forest's global feature importance for the symptoms the user selected.

## Tech stack

| Layer | Tools |
|---|---|
| Language | Python 3.10+ |
| UI | Streamlit, custom HTML/CSS, Font Awesome |
| ML | scikit-learn (RandomForest, KNN, GaussianNB), pandas, NumPy |
| Visualisation | Plotly |
| LLM | Llama 3.1 8B Instant via the Groq API |

## Quick start

**Prerequisites:** Python 3.10 or newer and `git`.

```bash
# 1. Clone
git clone https://github.com/DataWithOmer/Patient_Disease_Classifier.git
cd Patient_Disease_Classifier

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt "pandas<3"

# 4. (Optional) add your Groq key — see Configuration below

# 5. Run
streamlit run Overview.py
```

The app opens at <http://localhost:8501>.

> [!NOTE]
> `pandas<3` is required for now: `utils/preprocess.py` detects string columns with `dtype == "object"`, which pandas 3 no longer uses. See [Limitations](#limitations--known-issues).

## Configuration

The **Disease Predictor** and **Model Insights** pages work with no configuration. Model evaluation runs after data cleaning at startup. The **Health Assistant** page needs a free [Groq API key](https://console.groq.com/keys).

Create `.streamlit/secrets.toml` (it is git-ignored) — or copy the provided template:

```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

```toml
GROQ_API_KEY = "your-groq-api-key"
```

**Streamlit Community Cloud:** add the same key under *App settings → Secrets* instead of committing a file.

> [!IMPORTANT]
> Never commit `secrets.toml` or `.env` files. Both are listed in `.gitignore`.

## Usage

1. Open **Disease Predictor**, enter age and gender, and search for the symptoms you have (at least 2 are required).
2. Pick an analysis mode — *Quick Check*, *Balanced Analysis* or *Deep Analysis* (default).
3. Click **Predict Disease** to see the predicted condition, the model score, severity label, precautions and charts.
4. Open **Health Assistant** to ask follow-up questions in plain English.
5. Open **Model Insights** to see how each algorithm works and how it scored.

## Project structure

```text
Patient_Disease_Classifier/
├── Overview.py                  # Landing page / Streamlit entry point
├── model.py                     # Model training, prediction, feature importance
├── pages/
│   ├── 1_Disease_Predictor.py   # Symptom input, prediction and visual report
│   ├── 2_Model_Insights.py      # Algorithm explanations and accuracy cards
│   └── 3_Health_Assistant.py    # Groq / Llama 3.1 health Q&A
├── utils/
│   ├── __init__.py
│   └── preprocess.py            # Cleaning, encoding, precaution loader
├── data/
│   ├── dataset.csv              # Disease → symptom records
│   └── symptom_precaution.csv   # Precautions per disease
├── assets/
│   └── Logo.png
├── .streamlit/
│   └── secrets.toml.example     # Template for the Groq API key
├── requirements.txt
├── LICENSE
└── README.md
```

## Dataset

| | |
|---|---|
| Records | 4,920 |
| Diseases (classes) | 41 |
| Distinct symptoms | 131 |
| Symptom columns per record | up to 17 |
| Unique symptom combinations | **304** (the rest are exact duplicates) |

Each row lists a disease and up to 17 symptoms. Preprocessing converts rows to a binary matrix of shape `(4920, 131)`.

## Model evaluation

The pipeline removes exact duplicate feature/label rows and excludes symptom
combinations associated with conflicting disease labels before splitting the data.
Cross-validation runs only inside the training partition; a separate stratified
holdout partition is used for internal evaluation. The dashboard reports accuracy,
macro F1, and Jaccard similarity between each holdout pattern and its nearest
training pattern to make near-duplicate overlap more visible.

**Important:** the cross-validation and holdout sets are partitions of the same
curated source dataset, not independently collected patient records. A 100% score
on this dataset is not evidence of 100% real-world diagnostic accuracy. The
classifier's `predict_proba()` output is shown as an uncalibrated model score,
not as a verified probability or clinical confidence. Independent external
patient data and clinical validation are required before making claims about
generalization or diagnostic use.


The evaluation pipeline removes exact duplicate feature/label rows and excludes symptom combinations associated with conflicting disease labels **before** splitting the data. The cleaned records are divided using a stratified holdout split where class counts allow it. Classes with only one clean pattern remain in training and are reported as not independently testable.

- **Cross-validation:** Stratified cross-validation (up to 5 folds) runs on the training partition only. The number of folds is reduced when a disease class has fewer than five training examples; CV is marked unavailable if a class has fewer than two.
- **Holdout evaluation:** The untouched holdout partition is used for accuracy, macro precision, macro recall, macro F1-score, per-class precision/recall/F1, and confusion matrices.
- **External validation:** The app can evaluate a separately sourced CSV at `data/external_validation.csv`. It must use the same `Disease` and `Symptom_*` columns and must not overlap the training dataset. No external score is shown until such a dataset is supplied.

The Model Insights page reports measured results at runtime. Results describe performance on this symptom-pattern dataset only; they are not estimates of clinical accuracy.

## Limitations & known issues

- **Synthetic-style data.** Perfect scores reflect the dataset's structure, not clinical reliability (see above).
- **Limited pattern diversity.** Repeated records and conflicting symptom-to-disease mappings are removed before splitting. Some disease classes may have too few distinct patterns for a reliable holdout or five-fold CV.
- **pandas 3 incompatibility.** `utils/preprocess.py` only strips whitespace from `object` columns, so on pandas 3 some labels (`"Diabetes "`, `"Hypertension "`) keep trailing spaces and fall back to a default severity. Use `pandas<3` until this is fixed.
- **Age and gender are not model inputs.** They are collected and shown in the summary but do not affect the prediction.
- **Severity labels are hand-assigned** (see `severity_map` in `pages/1_Disease_Predictor.py`) and are not clinically validated.
- **Hard-coded dataset figures in the UI.** Some pages display "4,921 records / 42 diseases"; the dataset actually has 4,920 records and 41 diseases.
- **LLM answers can be wrong.** The Health Assistant is a general-purpose model with a scope-limiting prompt, not a clinical tool.

## Roadmap

- [x] Deduplicate before splitting; report cross-validated metrics, a confusion matrix and per-class precision/recall
- [ ] Cache trained models (`st.cache_resource`) or persist them with `joblib` instead of retraining on import
- [ ] Pin dependency versions and fix the pandas 3 string-dtype handling
- [ ] Per-prediction explanations (e.g. SHAP) instead of global feature importance
- [ ] Use age and gender as model features, or remove the inputs
- [ ] Unit tests for preprocessing and prediction, plus a CI workflow (GitHub Actions)
- [ ] Dockerfile for one-command deployment
- [ ] Conversation history in the Health Assistant

Have an idea? [Open an issue](https://github.com/DataWithOmer/Patient_Disease_Classifier/issues).

## Contributing

Contributions, issues and feature requests are welcome.

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature`
3. Commit your changes: `git commit -m "Add your feature"`
4. Push the branch: `git push origin feature/your-feature`
5. Open a Pull Request

Please keep PRs focused, and never include API keys or real patient data.

## License

Distributed under the MIT License. See [`LICENSE`](LICENSE) for details.

## Author

**Omer** — [@DataWithOmer](https://github.com/DataWithOmer)

If this project helped you, consider giving it a ⭐ — it helps others find it.

## Acknowledgements

- [Streamlit](https://streamlit.io/) for the app framework
- [scikit-learn](https://scikit-learn.org/) for the ML models
- [Plotly](https://plotly.com/python/) for interactive charts
- [Groq](https://groq.com/) and Meta's Llama 3.1 for the Health Assistant
- [Font Awesome](https://fontawesome.com/) for icons
