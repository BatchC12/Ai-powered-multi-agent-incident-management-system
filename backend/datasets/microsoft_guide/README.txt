Microsoft Security Incident Prediction (GUIDE) Dataset Directory
================================================================

Source: https://www.kaggle.com/datasets/Microsoft/microsoft-security-incident-prediction

Kaggle requires authentication (API key or Kaggle account login) to download this dataset.
To load it into MA-IMS:

Option 1 — Kaggle CLI / API Token:
1. Place your Kaggle API token at ~/.kaggle/kaggle.json (or use the Kaggle Sync form in the MA-IMS Datasets UI).
2. Run:
   kaggle datasets download -d Microsoft/microsoft-security-incident-prediction -p backend/datasets/microsoft_guide --unzip

Option 2 — Manual Download:
1. Download GUIDE_Train.csv and/or GUIDE_Test.csv from Kaggle.
2. Place the CSV file(s) in this directory (backend/datasets/microsoft_guide/) or upload them via the MA-IMS Datasets UI.
