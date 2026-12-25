# Used_Car_Price_Prediction
# Used Car Price Prediction System Using Machine Learning

A Flask web application that estimates the resale price of a used car from the Quikr listing dataset, using the Linear Regression workflow from the original notebook (`Quikr_Analysis.ipynb`).

## Project Overview

You choose a car name, company, manufacturing year, kilometers driven and fuel type. A scikit-learn pipeline trained on the cleaned dataset returns an estimated price (in Indian number format, e.g. `₹4,71,468`) and an approximate range. The model is trained once from the command line, saved to disk, and loaded once by the web app.

## Features

- Home page with dataset statistics calculated from the data (records, companies, fuel types, average price)
- Prediction form with searchable car-name autocomplete, automatic company fill, client and server validation, loading state and animated result
- Result card with estimated value, approximate range, input summary and disclaimer (also a no-JavaScript fallback page, `result.html`)
- Dataset explorer: search, sorting, pagination, company / fuel / year / price filters, CSV download
- Analytics dashboard with 7 interactive Chart.js charts
- Model performance page: R², MAE, RMSE, record counts, 5-fold cross-validated R², model comparison
- REST API, friendly error pages, CSRF protection on the HTML form, protected retraining endpoint
- Automated tests (pytest)

## Project Structure

```text
used-car-price-prediction/
├── app.py                      Flask application (pages, REST API, security, error pages)
├── requirements.txt
├── README.md
├── .gitignore
├── data/
│   ├── quikr_car.csv           Original dataset (892 rows)
│   └── Cleaned_Car_data.csv    Cleaned dataset (816 rows x 6 columns)
├── models/
│   ├── LinearRegressionModel.pkl   Trained pipeline (preprocessing + model)
│   └── model_metrics.json          Metrics calculated at training time
├── src/
│   ├── config.py               Paths and constants
│   ├── data_preprocessing.py   Cleaning
│   ├── train_model.py          Training, evaluation, model comparison
│   ├── predict.py              Validation and prediction
│   └── analytics.py            Dropdown values, statistics, chart data, dataset explorer
├── templates/                  base, index, predict, result, dataset, analytics,
│                               model_performance, about, error
├── static/                     css/style.css, js/ (main, prediction, dataset, analytics)
└── tests/                      test_preprocessing.py, test_prediction.py, test_routes.py
```

## Dataset

`data/quikr_car.csv` (892 raw rows) with six columns:

| Column | Meaning |
|---|---|
| `name` | Full car title from the listing |
| `company` | Manufacturer |
| `year` | Manufacturing year |
| `Price` | Asking price in rupees (text, may contain commas or "Ask For Price") |
| `kms_driven` | Distance driven (text such as `45,000 kms`) |
| `fuel_type` | Petrol, Diesel or LPG |

## Data Cleaning

`src/data_preprocessing.py` repeats the notebook's steps in the same order:

1. Keep rows where `year` is numeric; convert to integer
2. Remove rows where `Price` is `Ask For Price`; strip commas; convert to integer
3. Take the numeric part of `kms_driven` (drop `kms`, commas); remove non-numeric rows; convert to integer
4. Remove rows with missing `fuel_type`
5. Shorten `name` to its first three words
6. Reset the index and save `data/Cleaned_Car_data.csv` (816 rows × 6 columns)

Before training, rows with `Price >= 6,000,000` are removed, as in the notebook. The dataset explorer shows all 816 cleaned rows; the analytics charts and model use the filtered set.

## Machine Learning

- **Features:** `name, company, year, kms_driven, fuel_type`. **Target:** `Price`.
- **OneHotEncoder** encodes `name`, `company`, `fuel_type`. Categories come from the full dataset (as in the notebook); `handle_unknown="ignore"` makes unseen values safe.
- **ColumnTransformer** one-hot encodes the categorical columns and passes `year` and `kms_driven` through.
- **Pipeline** chains the transformer and `LinearRegression`, so the saved file does its own preprocessing.
- **Train/test split:** 80/20 with a fixed `random_state=42`.
- **Metrics:** R², MAE and RMSE on the test set, calculated at training time and written to `models/model_metrics.json`. A 5-fold cross-validated R² is stored too.
- **Model comparison:** Random Forest and Gradient Boosting are trained on the same split and shown for comparison. Linear Regression remains the deployed baseline.

### Results

Measured on the 163 test listings (652 used for training, fixed split, `random_state=42`):

| Model | R² Score | MAE | RMSE |
|---|---:|---:|---:|
| Linear Regression (deployed) | 0.5833 | ₹1,48,488 | ₹2,91,302 |
| Random Forest | 0.5508 | ₹1,21,976 | ₹3,02,457 |
| Gradient Boosting | 0.5108 | ₹1,55,105 | ₹3,15,631 |

5-fold cross-validated R² for Linear Regression: 0.64 ± 0.10. Your own run writes the exact figures to `models/model_metrics.json` and the Model Performance page.

### About the R² score

The notebook trained on 1,000 different random splits and kept the best (R² ≈ 0.92). That figure is the best of 1,000 draws, not what to expect on new data. This project uses one fixed split instead, and reports a lower score, with cross-validation to show how much it varies. R² is not an accuracy percentage. Run `python src/train_model.py` to see your current figures.

Predictions are floored at the cheapest listing in the dataset because Linear Regression can output negative values. The displayed range is simply ±10% around the estimate and is **not** a confidence interval.

## Installation

```bash
python -m venv venv
```

Windows: `venv\Scripts\activate`  
Linux/macOS: `source venv/bin/activate`

```bash
pip install -r requirements.txt
```

## Train Model

```bash
python src/data_preprocessing.py
python src/train_model.py
```

Add `--no-compare` to train only Linear Regression. A trained model and the cleaned data are already included. If you use a different scikit-learn version and loading fails, simply re-run the two commands above.

## Run Application

```bash
python app.py
```

Open http://127.0.0.1:5000

Optional environment variables: `SECRET_KEY` (session signing; random per start if unset), `ADMIN_TOKEN` (enables `/train`), `FLASK_DEBUG=1` (development only).

## Example Prediction

A 2019 Maruti Suzuki Swift, 45,000 km, Petrol (a combination present in the dataset) gives an estimate of about ₹4,66,293 with an approximate range of ±10%. In the web form, choose the car, enter the year and kilometers, select the fuel type and click **Estimate price**.

## API

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/predict` | JSON prediction |
| GET | `/api/companies` | Company list |
| GET | `/api/models` | Car names and the company each belongs to |
| GET | `/api/fuel-types` | Fuel types |
| GET | `/api/dataset` | Filtered, sorted, paginated rows |
| GET | `/api/analytics` | Chart data |
| POST | `/train` | Retrain (needs `ADMIN_TOKEN` env var and `X-Admin-Token` header) |

```bash
curl -X POST http://127.0.0.1:5000/api/predict -H "Content-Type: application/json" \
  -d '{"name":"Maruti Suzuki Swift","company":"Maruti","year":2019,"kms_driven":100,"fuel_type":"Petrol"}'
```

Errors return `{"success": false, "error": "..."}` with status 400 (invalid input), 415 (not JSON) or 503 (model/dataset unavailable).

Retrain without a restart:

```bash
ADMIN_TOKEN=secret python app.py
curl -X POST http://127.0.0.1:5000/train -H "X-Admin-Token: secret"
```

## Testing

```bash
python -m pytest -q
```

## Security notes

All input is validated server-side; stack traces are logged, never shown; the HTML form uses a session CSRF token; `/api/predict` accepts JSON only; models live outside `static/`; secrets come from environment variables; `/train` is disabled unless `ADMIN_TOKEN` is set. For public deployment, use a production WSGI server (e.g. gunicorn), HTTPS and a fixed `SECRET_KEY`.

## Limitations

The dataset is small (816 listings, 254 car names), so estimates for rare models are rough. The model knows nothing about condition, owners, location or market trends.
