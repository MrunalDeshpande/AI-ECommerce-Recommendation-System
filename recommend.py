import os
import pickle
import numpy as np
import pandas as pd
from config import Config
from database import get_db_connection
import model as ml_model

# Cached models
_CONTENT_MODEL = None
_SVD_MODEL = None
_DEEP_MODEL = None

def load_models():
    """Loads all trained recommendation models into memory."""
    global _CONTENT_MODEL, _SVD_MODEL, _DEEP_MODEL
    
    # Load Content-based model
    content_path = os.path.join(Config.MODEL_DIR, 'content_model.pkl')
    if os.path.exists(content_path) and _CONTENT_MODEL is None:
        with open(content_path, 'rb') as f:
            _CONTENT_MODEL = pickle.load(f)
            
    # Load Surprise SVD / custom CF model
    svd_path = os.path.join(Config.MODEL_DIR, 'svd_model.pkl')
    if os.path.exists(svd_path) and _SVD_MODEL is None:
        with open(svd_path, 'rb') as f:
            _SVD_MODEL = pickle.load(f)
            
    # Load Deep Learning (NCF) / fallback model
    deep_path = os.path.join(Config.MODEL_DIR, 'deep_model.h5')
    if os.path.exists(deep_path) and _DEEP_MODEL is None:
        try:
            _DEEP_MODEL = ml_model.load_ncf_model(deep_path)
        except Exception as e:
            print(f"Error loading deep learning model: {e}")
            _DEEP_MODEL = None

def get_product_details(product_ids):
    """Fetches full product details from SQLite for a list of product IDs, preserving order."""
    if not product_ids:
        return []
    conn = get_db_connection()
    placeholders = ','.join('?' for _ in product_ids)
    query = f"SELECT * FROM products WHERE id IN ({placeholders})"
    df = pd.read_sql_query(query, conn, params=product_ids)
    conn.close()
    
    # Sort products to match the exact input list order
    df['id'] = df['id'].astype(int)
    df_sorted = df.set_index('id').reindex(product_ids).reset_index()
    return df_sorted.dropna(subset=['name']).to_dict(orient='records')

# ==========================================================
# 1. CONTENT-BASED RECOMMENDATIONS (Item-to-Item Similarity)
# ==========================================================

def get_similar_products(product_id, top_n=5):
    """Returns top_n products similar to a given product_id based on content features."""
    load_models()
    if _CONTENT_MODEL is None:
        return []
        
    product_ids = _CONTENT_MODEL['product_ids']
    if product_id not in product_ids:
        return []
        
    target_idx = product_ids.index(product_id)
    sim_scores = list(enumerate(_CONTENT_MODEL['cosine_sim'][target_idx]))
    
    # Sort items based on similarity scores (descending), ignore target product itself
    sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)
    sim_scores = [x for x in sim_scores if product_ids[x[0]] != product_id]
    
    top_sim_ids = [product_ids[x[0]] for x in sim_scores[:top_n]]
    return get_product_details(top_sim_ids)

# ==========================================================
# 2. POPULAR AND TRENDING RECOMMENDATIONS (Fallback)
# ==========================================================

def get_popular_products(top_n=5):
    """Gets products sorted by average rating in the database."""
    conn = get_db_connection()
    query = """
        SELECT p.*, COUNT(r.id) as review_count
        FROM products p
        LEFT JOIN ratings r ON p.id = r.product_id
        GROUP BY p.id
        ORDER BY p.rating DESC, review_count DESC
        LIMIT ?
    """
    df = pd.read_sql_query(query, conn, params=(top_n,))
    conn.close()
    return df.to_dict(orient='records')

def get_trending_products(top_n=5):
    """Gets products sorted by order count in the database."""
    conn = get_db_connection()
    query = """
        SELECT p.*, COUNT(oi.id) as sales_count
        FROM products p
        LEFT JOIN order_items oi ON p.id = oi.product_id
        GROUP BY p.id
        ORDER BY sales_count DESC, p.rating DESC
        LIMIT ?
    """
    df = pd.read_sql_query(query, conn, params=(top_n,))
    conn.close()
    return df.to_dict(orient='records')

# ==========================================================
# 3. COLLABORATIVE, DEEP, AND HYBRID RECS FOR USERS
# ==========================================================

def get_user_ratings(user_id):
    """Retrieves ratings submitted by a specific user from SQLite."""
    conn = get_db_connection()
    query = "SELECT product_id, rating FROM ratings WHERE user_id = ?"
    cursor = conn.cursor()
    cursor.execute(query, (user_id,))
    rows = cursor.fetchall()
    conn.close()
    return {row['product_id']: row['rating'] for row in rows}

def get_all_product_ids():
    """Helper to load all product IDs."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM products WHERE availability = 1")
    ids = [row[0] for row in cursor.fetchall()]
    conn.close()
    return ids

def get_hybrid_recommendations(user_id, top_n=5, w_content=0.2, w_collaborative=0.4, w_deep=0.4):
    """
    Computes a hybrid score combining Content-based, Collaborative Filtering (SVD),
    and Deep Learning NCF model predictions for a user.
    """
    load_models()
    user_ratings = get_user_ratings(user_id)
    all_prods = get_all_product_ids()
    
    # Cold Start fallback: if user has rated fewer than 3 items, recommend popular/trending
    if len(user_ratings) < 3:
        # Mix trending and popular
        popular = get_popular_products(top_n=top_n)
        trending = get_trending_products(top_n=top_n)
        combined = []
        seen = set()
        for p in trending + popular:
            if p['id'] not in seen:
                seen.add(p['id'])
                combined.append(p)
            if len(combined) >= top_n:
                break
        return combined

    # Exclude products user has already rated
    candidates = [pid for pid in all_prods if pid not in user_ratings]
    if not candidates:
        return []

    # 1. Content Scores (based on user profile similarity)
    content_scores = {}
    if _CONTENT_MODEL is not None:
        product_ids = _CONTENT_MODEL['product_ids']
        sim_matrix = _CONTENT_MODEL['cosine_sim']
        
        # Build user profile by averaging TF-IDF similarity vectors of highly rated products
        pos_ratings = {pid: rate for pid, rate in user_ratings.items() if rate >= 3.0}
        
        if pos_ratings:
            profile_vector = np.zeros(len(product_ids))
            weight_sum = 0.0
            
            for pid, rating in pos_ratings.items():
                if pid in product_ids:
                    idx = product_ids.index(pid)
                    weight = rating - 2.5  # Positive weights for higher ratings
                    profile_vector += sim_matrix[idx] * weight
                    weight_sum += weight
                    
            if weight_sum > 0:
                profile_vector /= weight_sum
                
            # Score each candidate product against the profile vector
            for pid in candidates:
                if pid in product_ids:
                    idx = product_ids.index(pid)
                    content_scores[pid] = float(profile_vector[idx])
                else:
                    content_scores[pid] = 0.0
        else:
            content_scores = {pid: 0.0 for pid in candidates}
    else:
        content_scores = {pid: 0.0 for pid in candidates}

    # 2. Collaborative (SVD) Predictions
    collaborative_scores = {}
    if _SVD_MODEL is not None:
        for pid in candidates:
            # Predict ratings: values scaled from 1 to 5. Normalize score to [0, 1] range.
            pred = _SVD_MODEL.predict(user_id, pid).est
            collaborative_scores[pid] = (pred - 1.0) / 4.0
    else:
        collaborative_scores = {pid: 0.0 for pid in candidates}

    # 3. Deep Learning (NCF) Predictions
    deep_scores = {}
    if _DEEP_MODEL is not None:
        if isinstance(_DEEP_MODEL, ml_model.FallbackNCFModel):
            preds = _DEEP_MODEL.predict([user_id] * len(candidates), candidates)
            for pid, pred in zip(candidates, preds.flatten()):
                deep_scores[pid] = (float(pred) - 1.0) / 4.0
        else:
            # Keras Model
            try:
                user_inputs = np.array([user_id] * len(candidates))
                prod_inputs = np.array(candidates)
                preds = _DEEP_MODEL.predict([user_inputs, prod_inputs], verbose=0)
                for pid, pred in zip(candidates, preds.flatten()):
                    deep_scores[pid] = (float(pred) - 1.0) / 4.0
            except Exception as e:
                print(f"Error predicting with keras model: {e}")
                deep_scores = {pid: 0.0 for pid in candidates}
    else:
        deep_scores = {pid: 0.0 for pid in candidates}

    # Combine Scores
    hybrid_list = []
    for pid in candidates:
        c_score = content_scores.get(pid, 0.0)
        cf_score = collaborative_scores.get(pid, 0.0)
        d_score = deep_scores.get(pid, 0.0)
        
        # Hybrid formula
        hybrid_score = (w_content * c_score) + (w_collaborative * cf_score) + (w_deep * d_score)
        hybrid_list.append((pid, hybrid_score))

    # Sort descending
    hybrid_list.sort(key=lambda x: x[1], reverse=True)
    top_hybrid_ids = [x[0] for x in hybrid_list[:top_n]]
    
    return get_product_details(top_hybrid_ids)
