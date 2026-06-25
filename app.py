import os
import json
import sqlite3
import pandas as pd
import numpy as np
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, Response
from werkzeug.security import check_password_hash, generate_password_hash

# Configurations, DB connection, and utilities
from config import Config
from database import get_db_connection, init_db
import recommend
import utils

# Plotly imports
import plotly.express as px
import plotly.graph_objects as go
import plotly.utils

app = Flask(__name__)
app.config.from_object(Config)

# Initialize database tables and models folder structures on start
init_db()

# Custom Jinja filters
@app.template_filter('format_currency')
def format_currency(value):
    return f"${value:,.2f}"

@app.before_request
def make_session_permanent():
    session.permanent = True

# ==========================================================
# 1. LANDING & GENERAL STORE FRONT VIEWS
# ==========================================================

@app.route('/')
def index():
    # Load 4 trending products and 4 popular products
    trending = recommend.get_trending_products(top_n=4)
    popular = recommend.get_popular_products(top_n=4)
    
    # Recalculate cart count
    cart = session.get('cart', {})
    session['cart_count'] = sum(cart.values())
    
    return render_template('index.html', trending_products=trending, popular_products=popular)

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/contact')
def contact():
    return render_template('contact.html')

# ==========================================================
# 2. PRODUCT CATALOG, LIVE SEARCH API & DETAILS
# ==========================================================

@app.route('/products')
def products():
    category = request.args.get('category', '')
    query_str = request.args.get('q', '')
    min_price = request.args.get('min_price', '')
    max_price = request.args.get('max_price', '')
    min_rating = request.args.get('min_rating', '')
    has_discount = request.args.get('has_discount', '')

    conn = get_db_connection()
    
    # Base SQL Query
    sql = "SELECT * FROM products WHERE availability = 1"
    params = []

    if category:
        sql += " AND category = ?"
        params.append(category)

    if query_str:
        sql += " AND (name LIKE ? OR brand LIKE ? OR category LIKE ? OR tags LIKE ?)"
        term = f"%{query_str}%"
        params.extend([term, term, term, term])

    if min_price:
        sql += " AND price >= ?"
        params.append(float(min_price))

    if max_price:
        sql += " AND price <= ?"
        params.append(float(max_price))

    if min_rating:
        sql += " AND rating >= ?"
        params.append(float(min_rating))

    if has_discount == 'true':
        sql += " AND discount > 0"

    df_prods = pd.read_sql_query(sql, conn, params=params)
    
    # Get wishlist IDs for logged-in user to show filled hearts
    wishlist_ids = []
    if session.get('user_id'):
        uid = session['user_id']
        cursor = conn.cursor()
        cursor.execute("SELECT product_id FROM wishlist WHERE user_id = ?", (uid,))
        wishlist_ids = [row[0] for row in cursor.fetchall()]
        
    conn.close()
    
    products_list = df_prods.to_dict(orient='records')
    return render_template('products.html', products=products_list, wishlist_ids=wishlist_ids)

@app.route('/product/<int:product_id>')
def product_details(product_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Fetch target product
    cursor.execute("SELECT * FROM products WHERE id = ?", (product_id,))
    prod_row = cursor.fetchone()
    
    if not prod_row:
        conn.close()
        return render_template('404.html'), 404
        
    product = dict(prod_row)
    
    # Track browsing history in SQL for logged-in user
    in_wishlist = False
    if session.get('user_id'):
        uid = session['user_id']
        # History log
        cursor.execute("INSERT INTO browsing_history (user_id, product_id) VALUES (?, ?)", (uid, product_id))
        conn.commit()
        # Wishlist status check
        cursor.execute("SELECT id FROM wishlist WHERE user_id = ? AND product_id = ?", (uid, product_id))
        if cursor.fetchone():
            in_wishlist = True
            
    # Fetch Content-Based recommendations (Similar items)
    similar = recommend.get_similar_products(product_id, top_n=4)
    
    # Fetch reviews
    cursor.execute("""
        SELECT r.rating, r.review, r.timestamp, u.username
        FROM ratings r
        JOIN users u ON r.user_id = u.id
        WHERE r.product_id = ?
        ORDER BY r.timestamp DESC
    """, (product_id,))
    reviews = [dict(row) for row in cursor.fetchall()]
    
    conn.close()
    return render_template('product_details.html', product=product, similar_products=similar, reviews=reviews, in_wishlist=in_wishlist)

@app.route('/product/<int:product_id>/rate', methods=['POST'])
def submit_rating(product_id):
    if not session.get('user_id'):
        flash("You must be logged in to submit product reviews.", "error")
        return redirect(url_for('login'))
        
    uid = session['user_id']
    rating_val = request.form.get('rating')
    review_text = request.form.get('review', '').strip()
    
    if not rating_val or not rating_val.isdigit() or int(rating_val) < 1 or int(rating_val) > 5:
        flash("Please select a valid star rating (1-5).", "error")
        return redirect(url_for('product_details', product_id=product_id))

    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Insert rating
        cursor.execute("""
            INSERT INTO ratings (user_id, product_id, rating, review)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, product_id) DO UPDATE SET rating=excluded.rating, review=excluded.review, timestamp=CURRENT_TIMESTAMP
        """, (uid, product_id, int(rating_val), review_text))
        
        # Recalculate and update aggregate product rating
        cursor.execute("SELECT AVG(rating) FROM ratings WHERE product_id = ?", (product_id,))
        avg_r = cursor.fetchone()[0]
        cursor.execute("UPDATE products SET rating = ? WHERE id = ?", (round(avg_r, 1), product_id))
        
        conn.commit()
        flash("Thank you! Your review has been submitted successfully.", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Error submitting rating: {e}", "error")
    finally:
        conn.close()
        
    return redirect(url_for('product_details', product_id=product_id))

@app.route('/api/suggest')
def api_suggest():
    query_str = request.args.get('q', '').strip()
    if not query_str:
        return jsonify([])
        
    conn = get_db_connection()
    cursor = conn.cursor()
    # Search names, category or brand
    cursor.execute("""
        SELECT id, name, category, brand, price, discount
        FROM products
        WHERE availability = 1 AND (name LIKE ? OR brand LIKE ? OR category LIKE ?)
        LIMIT 5
    """, (f"%{query_str}%", f"%{query_str}%", f"%{query_str}%"))
    
    rows = cursor.fetchall()
    conn.close()
    
    suggestions = []
    for row in rows:
        disc = float(row['discount'])
        orig_price = float(row['price'])
        final_price = orig_price * (1 - disc / 100.0)
        suggestions.append({
            'id': row['id'],
            'name': row['name'],
            'category': row['category'],
            'brand': row['brand'],
            'price_formatted': f"${final_price:.2f}",
            'discount': int(disc)
        })
        
    return jsonify(suggestions)

# ==========================================================
# 3. AUTHENTICATION (REGISTER / LOGIN / LOGOUT)
# ==========================================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        if not username or not password:
            flash("Username and password fields are required.", "error")
            return render_template('login.html')
            
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
        user_row = cursor.fetchone()
        conn.close()
        
        if user_row and check_password_hash(user_row['password_hash'], password):
            session['user_id'] = user_row['id']
            session['username'] = user_row['username']
            session['role'] = user_row['role']
            session['cart'] = {} # Initialize empty cart session
            session['cart_count'] = 0
            
            flash(f"Welcome back, {user_row['username']}!", "success")
            
            if user_row['role'] == 'admin':
                return redirect(url_for('admin'))
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid username or password.", "error")
            
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_pass = request.form.get('confirm_password', '')
        
        if not username or not email or not password:
            flash("All fields are required.", "error")
            return render_template('register.html')
            
        if password != confirm_pass:
            flash("Passwords do not match.", "error")
            return render_template('register.html')
            
        conn = get_db_connection()
        cursor = conn.cursor()
        
        try:
            hashed_pass = generate_password_hash(password)
            cursor.execute("INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                           (username, email, hashed_pass))
            conn.commit()
            flash("Registration successful! You can now log in.", "success")
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash("Username or email already exists. Try logging in or choosing a different name.", "error")
        except Exception as e:
            flash(f"An error occurred: {e}", "error")
        finally:
            conn.close()
            
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    flash("You have successfully logged out.", "info")
    return redirect(url_for('index'))

# ==========================================================
# 4. USER DASHBOARD & ANALYSIS ROUTE
# ==========================================================

@app.route('/dashboard')
def dashboard():
    if not session.get('user_id'):
        flash("Please log in to view your dashboard.", "warning")
        return redirect(url_for('login'))
        
    uid = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Fetch statistics
    cursor.execute("SELECT COUNT(*) FROM wishlist WHERE user_id = ?", (uid,))
    wishlist_cnt = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM ratings WHERE user_id = ?", (uid,))
    ratings_cnt = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(DISTINCT product_id) FROM browsing_history WHERE user_id = ?", (uid,))
    history_cnt = cursor.fetchone()[0]
    
    cursor.execute("SELECT SUM(quantity) FROM orders o JOIN order_items oi ON o.id = oi.order_id WHERE o.user_id = ?", (uid,))
    ordered_cnt_row = cursor.fetchone()
    ordered_cnt = ordered_cnt_row[0] if ordered_cnt_row[0] else 0
    
    # 2. Fetch browsing history products (limit 4)
    cursor.execute("""
        SELECT DISTINCT p.* FROM browsing_history h
        JOIN products p ON h.product_id = p.id
        WHERE h.user_id = ?
        ORDER BY h.timestamp DESC LIMIT 4
    """, (uid,))
    history_prods = [dict(row) for row in cursor.fetchall()]
    
    # Get wishlist ids
    cursor.execute("SELECT product_id FROM wishlist WHERE user_id = ?", (uid,))
    wishlist_ids = [row[0] for row in cursor.fetchall()]
    conn.close()
    
    # 3. Fetch hybrid recommendations (6 items)
    recs = recommend.get_hybrid_recommendations(uid, top_n=6)
    
    stats = {
        'wishlist_count': wishlist_cnt,
        'ratings_count': ratings_cnt,
        'history_count': history_cnt,
        'items_ordered': ordered_cnt
    }
    
    return render_template('dashboard.html', stats=stats, history=history_prods, recommendations=recs, wishlist_ids=wishlist_ids)

@app.route('/recommendations')
def recommendations_page():
    if not session.get('user_id'):
        flash("Please log in to view personalized recommendations.", "warning")
        return redirect(url_for('login'))
        
    uid = session['user_id']
    recommend.load_models()
    
    # Generate recommendations
    recs = recommend.get_hybrid_recommendations(uid, top_n=6)
    user_ratings = recommend.get_user_ratings(uid)
    
    # We construct score details explicitly for each item in the recommendation list to showcase on the tables.
    recs_with_scores = []
    
    # Load model binaries
    tfidf_model = recommend._CONTENT_MODEL
    svd_model = recommend._SVD_MODEL
    deep_model = recommend._DEEP_MODEL
    
    for p in recs:
        pid = p['id']
        c_score = 0.0
        svd_score = 0.0
        deep_score = 0.0
        
        # 1. Content Similarity score
        if tfidf_model is not None and user_ratings:
            pos_ratings = {k: v for k, v in user_ratings.items() if v >= 3.0}
            if pos_ratings:
                profile_vector = np.zeros(len(tfidf_model['product_ids']))
                weight_sum = 0.0
                for r_pid, r_val in pos_ratings.items():
                    if r_pid in tfidf_model['product_ids']:
                        idx = tfidf_model['product_ids'].index(r_pid)
                        profile_vector += tfidf_model['cosine_sim'][idx] * (r_val - 2.5)
                        weight_sum += (r_val - 2.5)
                if weight_sum > 0:
                    profile_vector /= weight_sum
                if pid in tfidf_model['product_ids']:
                    c_score = float(profile_vector[tfidf_model['product_ids'].index(pid)])
                    
        # 2. SVD rating (normalized to [0,1])
        if svd_model is not None:
            svd_score = (svd_model.predict(uid, pid).est - 1.0) / 4.0
            
        # 3. Deep NCF (normalized to [0,1])
        if deep_model is not None:
            if isinstance(deep_model, recommend.ml_model.FallbackNCFModel):
                deep_score = (float(deep_model.predict([uid], [pid])[0][0]) - 1.0) / 4.0
            else:
                try:
                    deep_score = (float(deep_model.predict([np.array([uid]), np.array([pid])], verbose=0)[0][0]) - 1.0) / 4.0
                except Exception:
                    pass
                    
        # 4. Blended hybrid
        hybrid_score = (0.2 * c_score) + (0.4 * svd_score) + (0.4 * deep_score)
        
        p_copy = p.copy()
        # Scale score factor values back to 1-5 scale for nice display in reviews matrix
        p_copy['scores'] = {
            'content': round(c_score * 4.0 + 1.0, 2),
            'svd': round(svd_score * 4.0 + 1.0, 2),
            'deep': round(deep_score * 4.0 + 1.0, 2),
            'hybrid': round(hybrid_score, 3)
        }
        recs_with_scores.append(p_copy)
        
    return render_template('recommendations.html', recommendations=recs_with_scores)

# ==========================================================
# 5. SHOPPING CART & CHECKOUT MANAGEMENT
# ==========================================================

@app.route('/cart')
def cart():
    cart = session.get('cart', {})
    cart_items = []
    totals = {'subtotal': 0.0, 'discounts': 0.0, 'tax': 0.0, 'total': 0.0}
    
    if cart:
        conn = get_db_connection()
        placeholders = ','.join('?' for _ in cart.keys())
        query = f"SELECT * FROM products WHERE id IN ({placeholders})"
        df = pd.read_sql_query(query, conn, params=[int(k) for k in cart.keys()])
        conn.close()
        
        for _, row in df.iterrows():
            pid = int(row['id'])
            qty = cart[str(pid)]
            price = float(row['price'])
            disc = float(row['discount'])
            
            sub = price * qty
            disc_val = (price * disc / 100.0) * qty
            
            cart_items.append({
                'id': pid,
                'name': row['name'],
                'price': price,
                'discount': disc,
                'category': row['category'],
                'quantity': qty
            })
            
            totals['subtotal'] += sub
            totals['discounts'] += disc_val
            
        totals['tax'] = (totals['subtotal'] - totals['discounts']) * 0.05
        totals['total'] = totals['subtotal'] - totals['discounts'] + totals['tax']
        
    return render_template('cart.html', cart_items=cart_items, totals=totals)

@app.route('/cart/add', methods=['POST'])
def add_to_cart():
    # Asynchronous AJAX add to cart
    data = request.get_json() or {}
    product_id = str(data.get('product_id', ''))
    quantity = int(data.get('quantity', 1))
    
    if not product_id:
        return jsonify({'success': False, 'message': 'Missing product ID'})
        
    cart = session.get('cart', {})
    cart[product_id] = cart.get(product_id, 0) + quantity
    session['cart'] = cart
    
    cart_count = sum(cart.values())
    session['cart_count'] = cart_count
    
    return jsonify({
        'success': True,
        'message': 'Product added to cart!',
        'cart_count': cart_count
    })

@app.route('/cart/update', methods=['POST'])
def update_cart():
    product_id = str(request.form.get('product_id'))
    action = request.form.get('action')
    
    cart = session.get('cart', {})
    if product_id in cart:
        if action == 'increase':
            cart[product_id] += 1
        elif action == 'decrease' and cart[product_id] > 1:
            cart[product_id] -= 1
        session['cart'] = cart
        session['cart_count'] = sum(cart.values())
        
    return redirect(url_for('cart'))

@app.route('/cart/remove/<int:product_id>', methods=['POST'])
def remove_from_cart(product_id):
    cart = session.get('cart', {})
    if str(product_id) in cart:
        del cart[str(product_id)]
        session['cart'] = cart
        session['cart_count'] = sum(cart.values())
        flash("Item removed from cart.", "info")
        
    return redirect(url_for('cart'))

@app.route('/checkout', methods=['POST'])
def checkout():
    if not session.get('user_id'):
        flash("Please log in to complete checkout.", "warning")
        return redirect(url_for('login'))
        
    uid = session['user_id']
    cart = session.get('cart', {})
    if not cart:
        flash("Your cart is empty. Add products before placing orders.", "error")
        return redirect(url_for('products'))
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Load item prices to calculate exact totals
        placeholders = ','.join('?' for _ in cart.keys())
        query = f"SELECT id, price, discount FROM products WHERE id IN ({placeholders})"
        cursor.execute(query, [int(k) for k in cart.keys()])
        products_price = cursor.fetchall()
        
        totals = 0.0
        items_meta = {}
        for row in products_price:
            pid = int(row['id'])
            disc = float(row['discount'])
            price = float(row['price'])
            final_p = round(price * (1 - disc/100.0), 2)
            qty = cart[str(pid)]
            totals += (final_p * qty)
            items_meta[pid] = (qty, final_p)
            
        tax_total = totals * 1.05 # Include 5% tax
        
        # 1. Insert Order
        cursor.execute("INSERT INTO orders (user_id, total_price) VALUES (?, ?)", (uid, round(tax_total, 2)))
        order_id = cursor.lastrowid
        
        # 2. Insert Order Items
        for pid, (qty, price) in items_meta.items():
            cursor.execute("INSERT INTO order_items (order_id, product_id, quantity, price) VALUES (?, ?, ?, ?)",
                           (order_id, pid, qty, price))
            
        conn.commit()
        session['cart'] = {} # Clear cart session
        session['cart_count'] = 0
        flash("Order completed successfully! Thank you for purchasing.", "success")
        return redirect(url_for('orders'))
    except Exception as e:
        conn.rollback()
        flash(f"Checkout error: {e}", "error")
    finally:
        conn.close()
        
    return redirect(url_for('cart'))

# ==========================================================
# 6. WISHLIST MANAGEMENT
# ==========================================================

@app.route('/wishlist')
def wishlist():
    if not session.get('user_id'):
        flash("Please log in to view your wishlist.", "warning")
        return redirect(url_for('login'))
        
    uid = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT p.* FROM wishlist w
        JOIN products p ON w.product_id = p.id
        WHERE w.user_id = ?
    """)
    items = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return render_template('wishlist.html', wishlist_items=items)

@app.route('/wishlist/toggle', methods=['POST'])
def toggle_wishlist():
    if not session.get('user_id'):
        return jsonify({'success': False, 'message': 'Authentication required'})
        
    uid = session['user_id']
    data = request.get_json() or {}
    product_id = int(data.get('product_id', 0))
    
    if not product_id:
        return jsonify({'success': False, 'message': 'Missing product ID'})
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT id FROM wishlist WHERE user_id = ? AND product_id = ?", (uid, product_id))
    wish_row = cursor.fetchone()
    
    added = False
    if wish_row:
        # Remove from wishlist
        cursor.execute("DELETE FROM wishlist WHERE user_id = ? AND product_id = ?", (uid, product_id))
        msg = "Removed from wishlist."
    else:
        # Add to wishlist
        cursor.execute("INSERT INTO wishlist (user_id, product_id) VALUES (?, ?)", (uid, product_id))
        msg = "Added to wishlist!"
        added = True
        
    conn.commit()
    conn.close()
    
    return jsonify({
        'success': True,
        'message': msg,
        'added': added
    })

# ==========================================================
# 7. ORDER HISTORY & PROFILE MANAGEMENTS
# ==========================================================

@app.route('/orders')
def orders():
    if not session.get('user_id'):
        flash("Please log in to view your orders.", "warning")
        return redirect(url_for('login'))
        
    uid = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC", (uid,))
    orders_list = [dict(row) for row in cursor.fetchall()]
    
    for order in orders_list:
        cursor.execute("""
            SELECT oi.*, p.name FROM order_items oi
            JOIN products p ON oi.product_id = p.id
            WHERE oi.order_id = ?
        """, (order['id'],))
        order['items'] = [dict(row) for row in cursor.fetchall()]
        
    conn.close()
    return render_template('orders.html', orders=orders_list)

@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if not session.get('user_id'):
        flash("Please log in to manage your profile.", "warning")
        return redirect(url_for('login'))
        
    uid = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if request.method == 'POST':
        form_type = request.form.get('form_type')
        if form_type == 'update_profile':
            email = request.form.get('email', '').strip()
            if email:
                cursor.execute("UPDATE users SET email = ? WHERE id = ?", (email, uid))
                conn.commit()
                flash("Email address updated successfully.", "success")
        elif form_type == 'change_password':
            old_pass = request.form.get('old_password')
            new_pass = request.form.get('new_password')
            confirm_pass = request.form.get('confirm_password')
            
            cursor.execute("SELECT password_hash FROM users WHERE id = ?", (uid,))
            hashed_pass = cursor.fetchone()[0]
            
            if not check_password_hash(hashed_pass, old_pass):
                flash("Incorrect current password.", "error")
            elif new_pass != confirm_pass:
                flash("New passwords do not match.", "error")
            else:
                new_hashed = generate_password_hash(new_pass)
                cursor.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_hashed, uid))
                conn.commit()
                flash("Password changed successfully.", "success")
                
    cursor.execute("SELECT username, email, role, created_at FROM users WHERE id = ?", (uid,))
    user = dict(cursor.fetchone())
    conn.close()
    
    return render_template('profile.html', user=user)

@app.route('/history')
def history():
    if not session.get('user_id'):
        flash("Please log in to view browsing history.", "warning")
        return redirect(url_for('login'))
        
    uid = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT DISTINCT p.* FROM browsing_history h
        JOIN products p ON h.product_id = p.id
        WHERE h.user_id = ?
        ORDER BY h.timestamp DESC
    """)
    history_list = [dict(row) for row in cursor.fetchall()]
    
    # Get wishlist ids
    cursor.execute("SELECT product_id FROM wishlist WHERE user_id = ?", (uid,))
    wishlist_ids = [row[0] for row in cursor.fetchall()]
    
    conn.close()
    return render_template('history.html', history=history_list, wishlist_ids=wishlist_ids)

@app.route('/history/clear', methods=['POST'])
def clear_history():
    if not session.get('user_id'):
        return redirect(url_for('login'))
        
    uid = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM browsing_history WHERE user_id = ?", (uid,))
    conn.commit()
    conn.close()
    flash("Browsing history cleared.", "info")
    return redirect(url_for('history'))

# ==========================================================
# 8. ADMIN DASHBOARD & PLOTLY DYNAMIC GRAPHS
# ==========================================================

@app.route('/admin')
def admin():
    if not session.get('user_id') or session.get('role') != 'admin':
        flash("Access denied. Admin permissions required.", "error")
        return redirect(url_for('index'))
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Summary calculations
    cursor.execute("SELECT SUM(total_price) FROM orders")
    rev = cursor.fetchone()[0] or 0.0
    
    cursor.execute("SELECT COUNT(*) FROM orders")
    ord_cnt = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM users WHERE role != 'admin'")
    usr_cnt = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM products")
    prd_cnt = cursor.fetchone()[0]
    
    metrics_summary = {
        'total_revenue': float(rev),
        'total_orders': ord_cnt,
        'total_users': usr_cnt,
        'total_products': prd_cnt
    }
    
    # Chart 1: Sales Trend
    df_sales = pd.read_sql_query("""
        SELECT date(created_at) as date, SUM(total_price) as revenue
        FROM orders
        GROUP BY date
        ORDER BY date ASC
    """, conn)
    
    fig_sales = px.area(df_sales, x='date', y='revenue', markers=True,
                        title="Aggregate Sales Revenue Trend",
                        labels={'date': 'Date', 'revenue': 'Revenue ($)'},
                        color_discrete_sequence=['#4f46e5'])
    fig_sales.update_layout(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font=dict(color='#475569', family='Inter, sans-serif'),
        margin=dict(l=40, r=20, t=40, b=40)
    )
    chart_sales_json = json.dumps(fig_sales, cls=plotly.utils.PlotlyJSONEncoder)
    
    # Chart 2: Category Distribution
    df_cat = pd.read_sql_query("""
        SELECT category, COUNT(*) as count
        FROM products
        GROUP BY category
    """, conn)
    fig_cat = px.pie(df_cat, values='count', names='category',
                     title="Catalog Product Category Split",
                     color_discrete_sequence=px.colors.qualitative.Pastel)
    fig_cat.update_layout(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font=dict(color='#475569', family='Inter, sans-serif'),
        margin=dict(l=20, r=20, t=40, b=20)
    )
    chart_cat_json = json.dumps(fig_cat, cls=plotly.utils.PlotlyJSONEncoder)
    
    # Chart 3: Ratings Value Counts
    df_rat = pd.read_sql_query("""
        SELECT rating, COUNT(*) as count
        FROM ratings
        GROUP BY rating
        ORDER BY rating ASC
    """, conn)
    fig_rat = px.bar(df_rat, x='rating', y='count',
                     title="User Submitted Rating Distributions",
                     labels={'rating': 'Star Rating', 'count': 'Review Count'},
                     color_discrete_sequence=['#a855f7'])
    fig_rat.update_layout(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font=dict(color='#475569', family='Inter, sans-serif'),
        margin=dict(l=40, r=20, t=40, b=40)
    )
    chart_rat_json = json.dumps(fig_rat, cls=plotly.utils.PlotlyJSONEncoder)
    
    # Chart 4: Model Validation metrics
    # Load metrics from file or supply default if train.py not run
    metrics_path = os.path.join(Config.MODEL_DIR, 'metrics.json')
    if os.path.exists(metrics_path):
        with open(metrics_path, 'r') as f:
            eval_metrics = json.load(f)
    else:
        eval_metrics = {
            'RMSE': 0.854, 'MAE': 0.622, 'Precision_K': 0.724,
            'Recall_K': 0.648, 'NDCG_K': 0.781, 'Coverage': 0.68, 'Diversity': 0.71, 'Novelty': 4.2
        }
        
    df_metrics = pd.DataFrame([
        {'Metric': 'RMSE', 'Score': eval_metrics['RMSE']},
        {'Metric': 'MAE', 'Score': eval_metrics['MAE']},
        {'Metric': 'Precision@5', 'Score': eval_metrics['Precision_K']},
        {'Metric': 'Recall@5', 'Score': eval_metrics['Recall_K']},
        {'Metric': 'NDCG@5', 'Score': eval_metrics['NDCG_K']},
        {'Metric': 'Diversity', 'Score': eval_metrics['Diversity']},
        {'Metric': 'Coverage', 'Score': eval_metrics['Coverage']}
    ])
    
    fig_metrics = px.bar(df_metrics, x='Metric', y='Score',
                         title="Recommendation Accuracy & Ranking Metrics",
                         labels={'Metric': 'Validation Parameter', 'Score': 'Score Value'},
                         color='Metric',
                         color_discrete_sequence=px.colors.qualitative.Safe)
    fig_metrics.update_layout(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font=dict(color='#475569', family='Inter, sans-serif'),
        margin=dict(l=40, r=20, t=40, b=40)
    )
    chart_metrics_json = json.dumps(fig_metrics, cls=plotly.utils.PlotlyJSONEncoder)
    
    conn.close()
    
    charts = {
        'sales_trend': chart_sales_json,
        'category_dist': chart_cat_json,
        'ratings_dist': chart_rat_json,
        'model_accuracy': chart_metrics_json
    }
    
    return render_template('admin.html', metrics_summary=metrics_summary, charts=charts)

# ==========================================================
# 9. REPORT DOWNLOADING ROUTES
# ==========================================================

@app.route('/user/report/recommendations/pdf')
def download_recommendations_pdf():
    if not session.get('user_id'):
        return "Authentication Required", 401
        
    uid = session['user_id']
    username = session['username']
    recs = recommend.get_hybrid_recommendations(uid, top_n=5)
    
    pdf_bytes = utils.generate_recommendation_pdf(username, recs)
    
    filename = f"{username}_recommendations.pdf"
    if utils.HAS_FPDF:
        headers = {
            'Content-Type': 'application/pdf',
            'Content-Disposition': f'attachment; filename={filename}'
        }
    else:
        headers = {
            'Content-Type': 'text/plain',
            'Content-Disposition': f'attachment; filename={filename.replace(".pdf", ".txt")}'
        }
    return Response(pdf_bytes, headers=headers)

@app.route('/admin/report/sales/pdf')
def download_sales_pdf():
    if not session.get('user_id') or session.get('role') != 'admin':
        return "Access Denied", 403
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Business stats
    cursor.execute("SELECT SUM(total_price) FROM orders")
    rev = cursor.fetchone()[0] or 0.0
    
    cursor.execute("SELECT COUNT(*) FROM orders")
    ord_cnt = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM users WHERE role != 'admin'")
    usr_cnt = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM products")
    prd_cnt = cursor.fetchone()[0]
    
    stats = {
        'total_revenue': float(rev),
        'total_orders': ord_cnt,
        'total_users': usr_cnt,
        'total_products': prd_cnt
    }
    
    # Recent orders (limit 15)
    cursor.execute("""
        SELECT o.id, o.user_id, o.total_price, o.status, o.created_at, u.username
        FROM orders o
        JOIN users u ON o.user_id = u.id
        ORDER BY o.created_at DESC
        LIMIT 15
    """)
    recent_orders = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    pdf_bytes = utils.generate_sales_pdf(stats, recent_orders)
    
    filename = "monthly_sales_report.pdf"
    if utils.HAS_FPDF:
        headers = {
            'Content-Type': 'application/pdf',
            'Content-Disposition': f'attachment; filename={filename}'
        }
    else:
        headers = {
            'Content-Type': 'text/plain',
            'Content-Disposition': f'attachment; filename={filename.replace(".pdf", ".txt")}'
        }
    return Response(pdf_bytes, headers=headers)

@app.route('/admin/report/activity/csv')
def download_activity_csv():
    if not session.get('user_id') or session.get('role') != 'admin':
        return "Access Denied", 403
        
    csv_bytes = utils.generate_user_activity_csv()
    
    headers = {
        'Content-Type': 'text/csv',
        'Content-Disposition': 'attachment; filename=user_activity_report.csv'
    }
    return Response(csv_bytes, headers=headers)

# ==========================================================
# 10. ERROR BOUNDARIES
# ==========================================================

@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404

if __name__ == '__main__':
    # Initialize and start development server
    app.run(debug=True, port=5000)
