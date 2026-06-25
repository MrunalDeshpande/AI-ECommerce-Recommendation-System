# AI-Based E-Commerce Product Recommendation System

An intelligent, full-stack e-commerce store featuring a hybrid recommendation engine that blends item metadata similarity (TF-IDF Content Filtering), matrix factorization predicted scores (SVD Collaborative Filtering), and high-dimensional entity representations (Keras Neural Collaborative Filtering).

---

## Technical Stack
- **Backend:** Python, Flask, Jinja2, SQLite
- **Machine Learning & Pipeline:** Pandas, NumPy, Scikit-learn, SciPy, TensorFlow/Keras
- **Frontend & Design:** HTML5, CSS3 (Glassmorphism, custom Outfit/Inter typography), Bootstrap 5, Javascript
- **Visualization:** Plotly.js (dynamic sales trends, category splits, rating bar charts, and validation curves)
- **Reporting:** FPDF2 (PDF export of personalized recommendation summaries and administrative sales records)

---

## Project Structure
```text
ECommerce-Recommendation-System/
├── app.py                  # Flask Application server establishing HTTP route handlers
├── config.py               # Application configurations, directory paths, and secret keys
├── database.py             # SQLite DB manager establishing schema tables and index creators
├── recommend.py            # Blended Recommendation engine (Content, SVD, Deep NCF, Hybrid models)
├── train.py                # Pipeline generating datasets, populating SQLite, and training ML models
├── model.py                # Embeddings-based NCF Keras neural structure and SVD fallbacks
├── utils.py                # FPDF PDF report generators and CSV user log formatters
├── requirements.txt        # Package requirements
├── README.md               # System manual
├── models/                 # Saved models and statistics
│   ├── svd_model.pkl       # Serialized SVD / custom CF predictor
│   ├── content_model.pkl   # TF-IDF similarity grids
│   ├── deep_model.h5       # TensorFlow NCF neural network
│   └── metrics.json        # Saved evaluation metrics
├── dataset/                # Initial simulated raw datasets (users, products, ratings)
├── templates/              # Jinja2 HTML Page Layouts
└── static/                 # Styles and script assets (style.css, script.js, search.js)
```

---

## Core Features
1. **Curated Recommendations Feed:** Dashboard displaying personalized "Recommended for You" listings based on a weighted blend of content features, matrix factorization, and deep learning mappings.
2. **Explainable Recommendations:** A dedicated "Insights Analysis" screen demonstrating exactly how each model contributed (Content vs. SVD vs. NCF) to the final blended hybrid confidence index.
3. **AJAX Auto-suggest Search:** Floating search autocomplete listing matching product names, brands, and categories in real-time.
4. **Interactive Customer Reviews:** Rating form utilizing dynamic stars hover and click selections, updating aggregate ratings asynchronously.
5. **Shopping cart & wishlist operations:** Fully-functional cart quantity adjusters, tax estimation, and checkout order conversion.
6. **Admin analytics dashboard:** Slate-themed admin deck loaded with interactive Plotly area graphs, pie charts, rating bar charts, and model validation curves.
7. **Report exports:** Dynamic PDF generation for personalized product recommendations, sales records, and user activity CSV logging.

---

## Installation & Setup

### 1. Clone/Navigate to the Directory
Ensure you are in the project root:
```bash
cd ECommerce-Recommendation-System
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```
*Note: The application has built-in fallbacks. If TensorFlow or Surprise libraries encounter installation errors, the pipeline automatically compiles robust, custom-written numpy/scipy matrix engines to ensure 100% execution.*

### 3. Generate Database & Train Models
Run the training pipeline to generate synthetic data, populate the SQLite tables, train all recommendation modules, and export validation metrics:
```bash
python train.py
```

### 4. Run the Web Server
Launch the Flask development server:
```bash
python app.py
```
Open your browser and navigate to: `http://127.0.0.1:5000`

---

## Pre-configured Demo Accounts
To explore user and administrative capabilities without registering new accounts, use these preloaded credentials:

- **Administrator Account:**
  - **Username:** `admin`
  - **Password:** `admin123`
- **Standard Customer Account:**
  - **Username:** `alice`
  - **Password:** `password123`

---

## Evaluation Metrics Summary
The model outputs real-time validation checks saved in `models/metrics.json` and plotted on the Admin deck:
- **RMSE & MAE:** Measures rating prediction deviations.
- **Precision@K & Recall@K:** Evaluates recommendation hit rates.
- **NDCG@K:** Gauges ranking quality and discount factors.
- **Coverage, Diversity, & Novelty:** Monitors that item catalogs are widely recommended and not limited to popular items.
