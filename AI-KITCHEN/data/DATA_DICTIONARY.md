# Smart Kitchen AI - Demand Forecasting Data Dictionary

**Dataset Version:** 2.0.0 (Fresh Baseline)  
**Domain:** Commercial Kitchen Daily Dish Production & Sales Demand  
**Observations:** 14,600 daily records across 4 kitchens, 20 menu items, and 730 consecutive days (2024-01-01 to 2025-12-30).  
**Generation Methodology:** High-fidelity domain-driven generative simulation incorporating autoregressive lag momentum, day-of-week seasonality, annual monthly trends, promotional discounts, and weather shock adjustments.

---

## 1. Feature Specifications

| Column Name | Data Type | Units / Format | Valid Range | Nullable | Description & Domain Meaning |
|---|---|---|---|:---:|---|
| `date` | Date | `YYYY-MM-DD` | `2024-01-01` to `2025-12-30` | No | Calendar date of service. |
| `kitchen_id` | Integer | ID | `1` to `4` | No | Unique identifier of the kitchen unit/restaurant branch. |
| `menu_item_id` | Integer | ID | `1` to `20` | No | Unique identifier of the menu dish. |
| `dish_name` | String | Categorical | 20 unique dish names | No | Human-readable name of the culinary item (e.g., Margherita Pizza, Chicken Biryani). |
| `category` | String | Categorical | `Main Course`, `Starter`, `Bread`, `Dessert`, `Beverage` | No | Culinary menu section of the dish. |
| `base_price` | Float | Currency (\$) | `4.50` to `17.50` | No | Standard listed menu price without discounts. |
| `selling_price` | Float | Currency (\$) | `3.82` to `17.50` | No | Actual customer transaction price after active promotional discounts. |
| `day_of_week` | Integer | Ordinal | `0` (Monday) to `6` (Sunday) | No | Day of the week; Friday through Sunday exhibit peak customer dining rush. |
| `month` | Integer | Ordinal | `1` (January) to `12` (December) | No | Calendar month; captures seasonal culinary preferences (e.g. holiday surge in Dec). |
| `is_weekend` | Integer | Binary | `0` (Mon-Fri) or `1` (Sat-Sun) | No | Binary weekend flag indicating dining rush periods. |
| `promotion_active` | Integer | Binary | `0` (Inactive) or `1` (Active) | No | Indicates whether a 15% discount campaign was active for the dish. |
| `weather_condition` | String | Categorical | `Clear`, `Rainy`, `Cold`, `Extreme` | No | Weather condition impacting dine-in vs. comfort food delivery orders. |
| `previous_sales` | Float | Servings / Portions | `0.0` to `120.0` | No | **Lag-1 Feature:** Actual quantity of this dish sold yesterday in this kitchen. |
| `rolling_7_day_avg` | Float | Servings / Portions | `0.0` to `120.0` | No | **Smoothing Feature:** Moving average of sales over the past 7 days. |
| `quantity_sold` | Integer | Servings / Portions | `0` to `150` | No | **Target Variable ($y$):** Actual portion orders sold on that service date. |
| `revenue` | Float | Currency (\$) | `0.00` to `2500.00` | No | Total daily revenue earned from this dish ($\text{quantity\_sold} \times \text{selling\_price}$). |

---

## 2. Partitioning Strategy

| Split | Percentage | Date Range | Row Count | Purpose |
|---|:---:|---|:---:|---|
| **Training Set** (`data/train/train.csv`) | $70\%$ | `2024-01-01` to `2025-05-25` | 10,220 | Model parameter estimation and tree growth. |
| **Validation Set** (`data/validation/val.csv`) | $15\%$ | `2025-05-26` to `2025-09-12` | 2,200 | Hyperparameter tuning and early stopping. |
| **Testing Set** (`data/test/test.csv`) | $15\%$ | `2025-09-13` to `2025-12-30` | 2,180 | Unseen out-of-time evaluation of generalization performance. |

---

## 3. Real-World Limitations & Disclaimers
This dataset represents a synthetic, rule-based simulation benchmarked against commercial Food & Beverage (F&B) industry sales curves. While it faithfully captures day-of-week seasonality, autocorrelation, and promotional variance, actual production deployments must continuously retrain on live kitchen POS transaction data.

