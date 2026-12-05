# 🍽️ Smart Kitchen AI

**AI-Powered Commercial Kitchen Operations, Demand Forecasting & Food Waste Reduction Platform**

Smart Kitchen AI helps restaurant owners, head chefs, and kitchen managers predict dish demand, automate recipe-to-inventory depletion, plan daily kitchen prep, track food waste, and control food costs—combining a Flask + SQLAlchemy backend, an **XGBoost** demand forecasting pipeline, and optional **Google Gemini** culinary guidance.

---

## Key Capabilities

| Area | Implemented Capabilities |
| :--- | :--- |
| **Executive Dashboard** | Live KPI matrix (Inventory Items, Total Sales, Total Waste, Waste Rate, Food Cost Ratio, Kitchen Health Score), Chart.js demand/sales/waste visualizations, multi-branch kitchen switcher, and quick floor modals. |
| **Menu & Recipe Costing (BOM)** | Menu item CRUD, image upload with magic-byte & size validation, availability toggling (`is_available`), linked Bill of Materials (`Recipe` + `RecipeIngredient`), automatic food cost & profit margin calculation (`/api/menu/<id>/recalculate-cost`), and scaled ingredient requirements. |
| **Inventory & Stock Ledger** | Ingredient stock tracking with unit conversions (`kg`/`g`, `l`/`ml`), `cost_per_unit`, batch numbers, storage locations, expiry tracking, inventory valuation (`/api/inventory/<id>/valuation`), supplier delivery intake (`/receive`), and auditable `StockTransaction` history (`/transactions`). |
| **POS Sales & Auto-Depletion** | Daily sales recording, paginated & date-filtered history, bulk POS CSV/JSON import (`/api/sales/<id>/import-csv`), Lunch Rush ticket simulator (`/simulate-lunch`), and automatic recipe BOM inventory depletion on every sale. |
| **Rapid Food Waste Tracking** | Standard & 1-tap tablet quick waste logger (`/api/waste/quick`) with reason pills, waste cost calculation, high-waste item detection, and waste analytics/cost optimization summaries. |
| **AI Demand Forecasting** | Time-series `XGBRegressor` inference (`ml/predict.py`) trained on chronological kitchen demand features (`day_of_week`, `month`, `previous_sales`, `rolling_7_day_avg`) with heuristic fallback and decoupled Gemini operational explanations. |
| **Daily Prep & Smart Shopping** | Printable daily kitchen prep sheet (`/api/preparation/export/prep-sheet/<id>`) splitting morning batch vs. evening line finish, plus smart reorder lists (`/api/shopping/kitchen/<id>`). |
| **Health Score, Alerts & What-If** | Composite Kitchen Health Score (`overall_score`, grade, recommendations), automated alerts center (`/api/alerts/`), and what-if demand/prep scenario simulation (`/api/whatif/`). |
| **Analytics & CSV Exports** | Exportable CSV reports for sales, waste, and inventory (`/api/analytics/export/...`) plus menu performance and sales trend endpoints. |
| **Authentication** | User registration, login, and token-authenticated `/api/auth/me` profile support (`backend/routes/auth.py`). |

---

## System Architecture

```text
┌───────────────────────────────────────────────────────────────────┐
│                 Frontend (Jinja2 HTML5, CSS3, JS, Chart.js)       │
│   Dashboard · Menu · Recipes · Inventory · Sales · Waste · Prep   │
└───────────────────────────────┬───────────────────────────────────┘
                                │ REST JSON API (/api/*)
┌───────────────────────────────▼───────────────────────────────────┐
│                    Flask Application (AI-KITCHEN/app.py)          │
│   Blueprints: kitchen, menu, recipe, inventory, sales, waste,     │
│   prediction, demand, preparation, shopping, alerts, analytics,   │
│   health_score, whatif, inventory_intelligence, auth, data        │
└──────────┬──────────────────────────────┬─────────────────────────┘
           │                              │
┌──────────▼──────────────┐    ┌──────────▼─────────────────────────┐
│  SQLAlchemy ORM         │    │  AI & ML Layer                     │
│  • SQLite (default)     │    │  • XGBoost Regressor (model.pkl /  │
│  • PostgreSQL (prod)    │    │    model.json) + NumPy metrics     │
│  • StockTransactions    │    │  • Google Gemini API (optional)    │
└─────────────────────────┘    └────────────────────────────────────┘
```

---

## Project Structure

```text
smart-kitchen-ai/
├── app.py                        # Root launcher delegating to AI-KITCHEN/app.py
├── run.bat                       # Windows one-click local server launcher
├── render.yaml                   # Render deployment configuration (gunicorn app:app)
├── requirements.txt              # Python dependencies
├── .env.example                  # Sample environment configuration
└── AI-KITCHEN/
    ├── app.py                    # Flask app, error handlers, page routes & /health
    ├── wsgi.py                   # Production WSGI entrypoint
    ├── backend/
    │   ├── models/               # SQLAlchemy models (Kitchen, MenuItem, Recipe,
    │   │                         # Inventory, Sales, Waste, Prediction, Alert,
    │   │                         # User, Supplier, PurchaseOrder, StockTransaction,
    │   │                         # PreparationPlan)
    │   ├── routes/               # 17 Flask API blueprints
    │   ├── services/             # Business logic, analytics, Gemini & demand services
    │   └── utils/                # Config & database/schema compatibility helpers
    ├── ml/
    │   ├── generate_dataset.py   # Parametric multi-kitchen synthetic dataset generator
    │   ├── validate_data.py      # Dataset schema, null & range validator
    │   ├── preprocessing.py      # Chronological leakage-free feature preprocessor
    │   ├── train.py              # XGBoost + OLS + Lag-1 training & evaluation
    │   ├── predict.py            # Cached runtime inference with heuristic fallback
    │   ├── feature_config.py     # Canonical feature definitions
    │   ├── model.pkl             # Trained XGBoost model artifact
    │   └── model.json            # Portable native XGBoost tree weights
    ├── data/
    │   ├── raw/                  # Master dataset (kitchen_demand_dataset.csv)
    │   ├── train/                # Chronological train split (10,220 rows)
    │   ├── validation/           # Chronological validation split (2,200 rows)
    │   ├── test/                 # Chronological holdout test split (2,180 rows)
    │   ├── processed/            # Preprocessed training matrix
    │   ├── DATA_DICTIONARY.md    # Dataset schema & domain definitions
    │   └── EVALUATION_REPORT.md  # Benchmark & overfitting audit report
    ├── static/                   # CSS design system, JS helpers & uploads
    ├── templates/                # Responsive SaaS Jinja2 HTML pages
    └── tests/                    # Automated pytest suite (45 tests)
```

---

## Quick Start (Local Setup)

### 1. Clone & Create a Virtual Environment

```powershell
git clone https://github.com/amarcodes267/smart-kitchen-ai.git
cd smart-kitchen-ai

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*(On macOS/Linux: `source .venv/bin/activate`)*

### 2. Configure Environment Variables

Copy `.env.example` to `.env` and adjust as needed:

```powershell
Copy-Item .env.example .env
```

Key variables in `.env`:
- `SECRET_KEY`: Flask session/token signing secret (change in production).
- `DATABASE_URL`: Defaults to `sqlite:///smart_kitchen.db` locally; supports PostgreSQL (`postgresql://...`) in production.
- `GEMINI_API_KEY`: *(Optional)* Enables Google Gemini recipe generation & natural-language explanations. Without it, built-in deterministic fallbacks remain active.

### 3. Run the Application

```powershell
.\.venv\Scripts\python.exe app.py
```

Or on Windows, double-click `run.bat`.

Open your browser at:
- **Home**: `http://127.0.0.1:5000/`
- **Dashboard**: `http://127.0.0.1:5000/dashboard`
- **Kitchen Setup**: `http://127.0.0.1:5000/kitchen-setup`
- **Health Check**: `http://127.0.0.1:5000/health`

---

## Machine Learning Demand Forecasting Pipeline

The forecasting pipeline predicts daily dish portions (`quantity_sold`) using strictly non-leaking trailing features:
`day_of_week`, `month`, `previous_sales`, and `rolling_7_day_avg`.

### Dataset Notice
Because commercial restaurant POS data is proprietary, the training pipeline uses a **reproducible synthetic commercial simulation** (`AI-KITCHEN/ml/generate_dataset.py`) spanning **14,600 daily records** across **4 kitchen concepts**, **20 menu items**, and **730 days (2024-01-01 to 2025-12-30)** with strict chronological splitting:
- **Train**: 2024-01-01 to 2025-05-25 (`10,220` rows)
- **Validation**: 2025-05-26 to 2025-09-12 (`2,200` rows)
- **Test (Holdout)**: 2025-09-13 to 2025-12-30 (`2,180` rows)

### Unseen Test Set Benchmarks
From `AI-KITCHEN/data/EVALUATION_REPORT.md`:

| Model | MAE (portions) | MSE | RMSE (portions) | R² Score |
| :--- | :---: | :---: | :---: | :---: |
| **Naive Lag-1 Heuristic** | 4.4234 | 33.4922 | 5.7872 | 0.8249 |
| **Linear Regression (OLS)** | 3.2508 | 18.6283 | 4.3160 | 0.9026 |
| **XGBoost Regressor (Tuned)** | **3.1646** | **17.8523** | **4.2252** | **0.9067** |

- **Generalization Gap (Train vs. Test MAE)**: `0.3870` portions (`R²` diff: `0.0065`).

### Retrain From Scratch

```powershell
.\.venv\Scripts\python.exe AI-KITCHEN\ml\generate_dataset.py
.\.venv\Scripts\python.exe AI-KITCHEN\ml\validate_data.py
.\.venv\Scripts\python.exe AI-KITCHEN\ml\preprocessing.py
.\.venv\Scripts\python.exe AI-KITCHEN\ml\train.py
```

---

## Core API Endpoints

| Domain | Endpoints |
| :--- | :--- |
| **System** | `GET /health` |
| **Auth** | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout` |
| **Kitchens** | `GET /api/kitchen/`, `POST /api/kitchen/`, `GET /api/kitchen/<id>`, `DELETE /api/kitchen/<id>` |
| **Menu** | `GET /api/menu/<kitchen_id>`, `POST /api/menu/`, `PUT /api/menu/<id>`, `DELETE /api/menu/<id>`, `POST /api/menu/<id>/image`, `POST /api/menu/<id>/toggle-availability`, `POST /api/menu/<id>/recalculate-cost` |
| **Recipes** | `POST /api/recipe/generate`, `POST /api/recipe/`, `GET /api/recipe/kitchen/<kitchen_id>`, `GET/PUT/DELETE /api/recipe/<id>`, `GET /api/recipe/<id>/calculate-requirements` |
| **Inventory** | `GET /api/inventory/<kitchen_id>`, `POST /api/inventory/`, `PUT/DELETE /api/inventory/<id>`, `GET /api/inventory/<kitchen_id>/valuation`, `POST /api/inventory/<kitchen_id>/receive`, `GET /api/inventory/<kitchen_id>/transactions`, `GET /api/inventory-intelligence/kitchen/<kitchen_id>` |
| **Sales & POS** | `POST /api/sales/`, `GET /api/sales/<kitchen_id>`, `POST /api/sales/<kitchen_id>/import-csv`, `POST /api/sales/<kitchen_id>/simulate-lunch`, `DELETE /api/sales/<sale_id>` |
| **Waste** | `POST /api/waste/`, `POST /api/waste/quick`, `GET /api/waste/<kitchen_id>`, `GET /api/waste/<kitchen_id>/summary`, `GET /api/waste/<kitchen_id>/by-item`, `GET /api/waste/<kitchen_id>/high-waste`, `GET /api/waste/<kitchen_id>/analytics`, `GET /api/waste/<kitchen_id>/costs` |
| **Forecast & Prep** | `POST /api/prediction/`, `GET /api/demand/kitchen/<id>`, `GET /api/demand/kitchen/<id>/weekly`, `GET /api/demand/kitchen/<id>/trends`, `POST /api/preparation/`, `GET /api/preparation/export/prep-sheet/<kitchen_id>` |
| **Intelligence & Exports** | `GET /api/shopping/kitchen/<id>`, `GET /api/health-score/kitchen/<id>`, `GET/POST /api/alerts/kitchen/<id>...`, `POST /api/whatif/demand-increase`, `POST /api/whatif/preparation-reduction`, `GET /api/analytics/export/<sales|waste|inventory>/<kitchen_id>` |

---

## Testing

Run the full automated test suite (45 tests covering API validation, recipe costing, BOM inventory depletion, ML prediction boundaries, cascade deletions, CSV import/export, and auth):

```powershell
.\.venv\Scripts\python.exe -m pytest AI-KITCHEN/tests
```

---

## Production Deployment (Gunicorn / Render)

The repository includes `render.yaml` and `AI-KITCHEN/wsgi.py`:

```bash
pip install -r requirements.txt
gunicorn app:app
```

Ensure `FLASK_ENV=production`, a strong `SECRET_KEY`, and a persistent `DATABASE_URL` (e.g., PostgreSQL) are configured in your hosting environment.
