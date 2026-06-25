import os
import random
import json
import pickle
import sqlite3
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from werkzeug.security import generate_password_hash

# Configurations and DB
from config import Config
from database import get_db_connection, init_db
import model as ml_model

# Try to import Surprise. If not available, we use a custom fallback.
try:
    from surprise import SVD, Dataset, Reader
    from surprise.model_selection import train_test_split as surprise_split
    HAS_SURPRISE = True
except ImportError:
    HAS_SURPRISE = False

# Ensure configurations are ready
Config.init_app()

# ==========================================================
# 1. SYNTHETIC DATA GENERATION
# ==========================================================

def generate_synthetic_data():
    print("Generating synthetic dataset...")
    
    # --- A. PRODUCTS DATA ---
    categories = {
        'Electronics': [
            ('Pro Wireless Headphones', 'Active noise cancelling over-ear bluetooth headphones.', 149.99, 'AudioMax', 'audio, wireless, bluetooth, headphones, noise cancelling'),
            ('Smart Fitness Watch', 'Waterproof fitness tracker with heart rate monitor.', 89.99, 'FitLife', 'wearable, watch, fitness, smart, tracker'),
            ('Ultra HD Projector', '4K home theater cinema projector with screen.', 399.99, 'VisionPro', 'projector, 4k, theater, video, cinema'),
            ('Bluetooth Mini Speaker', 'Portable outdoor waterproof speaker with deep bass.', 39.99, 'SoundBox', 'audio, portable, speaker, bluetooth, waterproof'),
            ('Mechanical Keyboard', 'RGB backlit mechanical gaming keyboard with blue switches.', 79.99, 'KeyTouch', 'gaming, keyboard, mechanical, rgb, computer'),
            ('Wireless Ergonomic Mouse', 'Silent clicking rechargeable vertical mouse.', 29.99, 'KeyTouch', 'mouse, ergonomic, wireless, computer, office'),
            ('Dual Monitor Stand', 'Heavy duty adjustable desk mount double arm bracket.', 49.99, 'DeskUp', 'monitor, stand, desk, office, accessories'),
            ('Noise Cancelling Earbuds', 'True wireless stereo earbuds with charging case.', 59.99, 'AudioMax', 'earbuds, wireless, audio, bluetooth'),
            ('1080p Webcam', 'USB streaming camera with autofocus and dual mic.', 34.99, 'VisionPro', 'webcam, video, streaming, computer, camera'),
            ('Fast Charging Power Bank', '20000mAh portable external battery charger.', 24.99, 'PowerUp', 'battery, powerbank, portable, charger, mobile')
        ],
        'Fashion': [
            ('Classic Slim Jeans', 'Premium denim slim fit stretchable blue jeans.', 49.99, 'LeviCorp', 'clothing, jeans, denim, mens, pants'),
            ('Leather Bomber Jacket', 'Genuine leather casual zipper coat jacket.', 129.99, 'UrbanStyle', 'clothing, jacket, leather, apparel, outerwear'),
            ('Running Sports Shoes', 'Lightweight breathable mesh athletic trainers.', 69.99, 'Stride', 'shoes, athletic, sports, running, footwear'),
            ('Vintage Quartz Watch', 'Analog leather strap wrist watch for men.', 85.00, 'Timepiece', 'watch, luxury, vintage, accessory'),
            ('Summer Floral Dress', 'Short sleeve casual beach dress with pockets.', 39.99, 'UrbanStyle', 'dress, clothing, summer, womens, apparel'),
            ('Canvas Backpack', 'Water resistant travel school laptop daypack.', 34.99, 'PackIt', 'backpack, travel, bag, school, luggage'),
            ('Polarized Sunglasses', 'UV400 protection retro round frame eyewear.', 19.99, 'ShadeCo', 'sunglasses, fashion, accessory, uv, eyewear'),
            ('Woolen Winter Scarf', 'Soft warm knit long scarf wrap for winter.', 14.99, 'WarmUp', 'scarf, winter, knit, clothing, accessory'),
            ('Comfort Slip-on Loafers', 'Casual breathable lightweight walking shoes.', 45.00, 'Stride', 'shoes, loafers, casual, slipon, footwear'),
            ('Activewear Gym Shorts', 'Quick dry athletic training shorts with pockets.', 22.99, 'Stride', 'clothing, shorts, gym, activewear, sports')
        ],
        'Home & Kitchen': [
            ('Programmable Coffee Maker', '12-cup drip coffee machine with thermal carafe.', 79.99, 'BrewMaster', 'coffee, kitchen, maker, appliance, brewer'),
            ('Digital Air Fryer', 'Large capacity oil-free convection air cooker.', 99.99, 'CookPro', 'airfryer, kitchen, appliance, cooker, oilfree'),
            ('Stainless Steel Knife Set', '15-piece chef kitchen block knife set.', 64.99, 'ChefGrade', 'knives, kitchen, cutlery, cooking, tools'),
            ('Non-stick Frying Pan', '10-inch hard anodized aluminum skillet.', 29.99, 'ChefGrade', 'pan, skillet, kitchen, cooking, cookware'),
            ('Electric Kettle', 'Cordless glass teapot with auto shutoff.', 27.99, 'BrewMaster', 'kettle, tea, electric, boiling, water'),
            ('Robot Vacuum Cleaner', 'Smart self-charging robotic floor sweeper.', 199.99, 'CleanHome', 'vacuum, robot, cleaner, home, smart'),
            ('Memory Foam Pillow', 'Orthopedic neck support sleeping pillow.', 32.50, 'SleepWell', 'pillow, bed, bedding, sleep, home'),
            ('Aromatherapy Diffuser', 'Ultrasonic cool mist humidifier with LED lights.', 21.99, 'RelaxCo', 'diffuser, mist, aroma, humidifier, home'),
            ('Silicone Cooking Utensils', '12-piece heat resistant non-stick spatulas.', 23.99, 'ChefGrade', 'utensils, kitchen, cooking, tools, silicone'),
            ('Stackable Storage Bins', '6-pack plastic organizer drawers with lids.', 39.99, 'CleanHome', 'storage, organizer, bins, home, box')
        ],
        'Books': [
            ('The Silent Mystery', 'A thrilling psychological detective suspense novel.', 14.99, 'Pinnacle Books', 'book, novel, mystery, suspense, thriller'),
            ('Python Masterclass', 'Comprehensive guide to programming and data science.', 44.99, 'TechPress', 'book, textbook, python, coding, computer'),
            ('Healthy Eating Cookbook', '100 easy delicious low-carb recipes.', 19.99, 'Pinnacle Books', 'book, cookbook, recipes, cooking, health'),
            ('Path to Mindfulness', 'Simple steps to reduce anxiety and find peace.', 12.99, 'LifeGuides', 'book, selfhelp, mindfulness, meditation, life'),
            ('History of Tomorrow', 'A deep dive into historical impacts on future tech.', 22.50, 'TechPress', 'book, history, tech, future, society'),
            ('Spacetime Voyage', 'Hard science fiction epic journey across galaxies.', 15.99, 'Pinnacle Books', 'book, scifi, novel, science, space'),
            ('Start Your Business', 'Step by step guide to launching a lean startup.', 26.99, 'LifeGuides', 'book, business, startup, guide, finance'),
            ('Creative Writing Prompts', 'Exercises and ideas to unlock your imagination.', 11.99, 'Pinnacle Books', 'book, creative, writing, workbook, hobby'),
            ('Childhood Adventures', 'Illustrated collection of classic fairy tales.', 17.99, 'KidBooks', 'book, children, stories, tales, fiction'),
            ('Digital Photography Guide', 'Learn manual controls, composition, and editing.', 28.00, 'TechPress', 'book, photography, manual, guide, hobby')
        ],
        'Beauty': [
            ('Vitamin C Facial Serum', 'Brightening anti-aging serum with hyaluronic acid.', 22.99, 'GlowBio', 'skincare, serum, facial, beauty, vitamin'),
            ('Hydrating Moisturizer', 'Daily lightweight facial moisturizing gel cream.', 18.50, 'GlowBio', 'skincare, cream, moisturizer, facial, beauty'),
            ('Matte Liquid Lipstick', 'Long lasting waterproof velvet lip makeup.', 15.99, 'Glamour', 'makeup, lip, lipstick, beauty, cosmetics'),
            ('Charcoal Peel-off Mask', 'Deep cleansing blackhead remover mud mask.', 12.99, 'GlowBio', 'skincare, mask, charcoal, cleansing, beauty'),
            ('Argan Oil Hair Treatment', 'Nourishing repair serum for dry damaged hair.', 24.99, 'SilkHair', 'haircare, oil, argan, repair, beauty'),
            ('Eyeshadow Palette', '18-shade shimmer and matte warm nude eyeshadows.', 29.99, 'Glamour', 'makeup, eyes, eyeshadow, beauty, cosmetics'),
            ('Hydrating Sunscreen SPF50', 'Broad spectrum lightweight non-greasy lotion.', 16.99, 'GlowBio', 'skincare, sunscreen, uv, beauty, lotion'),
            ('Gentle Foaming Cleanser', 'Daily face wash for sensitive skin types.', 14.50, 'GlowBio', 'skincare, cleanser, wash, facial, beauty'),
            ('Volumizing Mascara', 'Smudgeproof lengthening black lash cosmetics.', 11.99, 'Glamour', 'makeup, eyes, mascara, beauty, lash'),
            ('Tea Tree Essential Oil', '100% pure organic aromatherapy skin oil.', 9.99, 'RelaxCo', 'oil, organic, skin, tea tree, beauty')
        ],
        'Sports': [
            ('Non-slip Yoga Mat', 'Extra thick eco-friendly fitness exercise mat.', 24.99, 'FitLife', 'sports, gym, fitness, yoga, exercise'),
            ('Adjustable Dumbbells Set', 'Selectable weight hand weights for home gym.', 189.99, 'IronCore', 'sports, weights, dumbbells, gym, fitness'),
            ('Double Camping Hammock', 'Portable lightweight nylon parachute hammock.', 29.99, 'Outbound', 'sports, camping, hammock, outdoor, travel'),
            ('Stainless Water Bottle', 'Double wall vacuum insulated flask 32oz.', 18.99, 'Outbound', 'sports, bottle, water, flask, outdoor'),
            ('Resistance Band Set', '5-piece exercise cords with handles and anchors.', 15.99, 'FitLife', 'sports, fitness, bands, exercise, gym'),
            ('Waterproof Backpack', '40L outdoor hiking camping trekking rucksack.', 42.90, 'Outbound', 'sports, hiking, backpack, bag, camping'),
            ('Speed Jump Rope', 'Adjustable cable skip rope for fitness training.', 9.99, 'FitLife', 'sports, rope, skipping, cardio, fitness'),
            ('Snorkel Mask Set', 'Panoramic view anti-fog diving gear.', 34.99, 'Outbound', 'sports, snorkel, mask, diving, outdoor'),
            ('Agility Ladder Set', 'Speed training kit with cones and stakes.', 19.99, 'FitLife', 'sports, agility, speed, soccer, fitness'),
            ('Camping Sleeping Pad', 'Self-inflating lightweight backpacking mattress.', 38.50, 'Outbound', 'sports, sleeping, pad, camping, mattress')
        ]
    }

    products_list = []
    prod_id = 1
    for cat, items in categories.items():
        for name, desc, price, brand, tags in items:
            # Let's generate dummy images (using category icons or generic names)
            image_name = f"{cat.lower().replace(' & ', '_')}_{prod_id}.jpg"
            products_list.append({
                'id': prod_id,
                'name': name,
                'description': desc,
                'price': price,
                'category': cat,
                'brand': brand,
                'rating': round(random.uniform(3.5, 4.9), 1),
                'discount': random.choice([0.0, 0.0, 10.0, 15.0, 20.0, 25.0]),
                'availability': 1 if random.random() > 0.05 else 0,
                'image_url': f"/static/images/uploads/{image_name}",
                'tags': tags
            })
            prod_id += 1

    df_products = pd.DataFrame(products_list)
    os.makedirs(Config.DATASET_DIR, exist_ok=True)
    df_products.to_csv(os.path.join(Config.DATASET_DIR, 'products.csv'), index=False)

    # --- B. USERS DATA ---
    users_list = []
    # Add an admin user explicitly
    users_list.append({
        'id': 1,
        'username': 'admin',
        'email': 'admin@ecommerce.com',
        'password_hash': generate_password_hash('admin123'),
        'role': 'admin'
    })
    
    usernames = ['alice', 'bob', 'charlie', 'david', 'emma', 'frank', 'grace', 'henry', 'ivy', 'jack', 
                 'kate', 'leo', 'mia', 'nathan', 'olivia', 'peter', 'quinn', 'rose', 'sam', 'tina', 
                 'ulysses', 'victor', 'wendy', 'xavier', 'yolanda', 'zach', 'amber', 'brian', 'clara', 'daniel',
                 'eliza', 'fred', 'gloria', 'harris', 'irene', 'jake', 'karen', 'luke', 'mary', 'noah',
                 'owen', 'paula', 'ryan', 'sophia', 'tim', 'valerie', 'will', 'zoey', 'alex', 'blake']
    
    # 50 users total
    user_personas = {} # Store user ID -> category preference for realistic recommendations
    for u_id in range(2, 52):
        name = usernames[u_id - 2]
        # Assign preference persona
        persona = random.choice(['Tech Lovers', 'Fashionistas', 'Home Cooks', 'Readers', 'Athletes', 'Beauty Care'])
        user_personas[u_id] = persona
        
        users_list.append({
            'id': u_id,
            'username': name,
            'email': f"{name}@example.com",
            'password_hash': generate_password_hash('password123'),
            'role': 'user'
        })
        
    df_users = pd.DataFrame(users_list)
    df_users.to_csv(os.path.join(Config.DATASET_DIR, 'users.csv'), index=False)

    # --- C. RATINGS & PURCHASES DATA ---
    # Assign higher ratings to user's preferred categories
    persona_mapping = {
        'Tech Lovers': 'Electronics',
        'Fashionistas': 'Fashion',
        'Home Cooks': 'Home & Kitchen',
        'Readers': 'Books',
        'Athletes': 'Sports',
        'Beauty Care': 'Beauty'
    }

    ratings_list = []
    orders_list = []
    order_items_list = []
    history_list = []
    wishlist_list = []
    
    order_id_counter = 1
    
    for u_id, persona in user_personas.items():
        pref_cat = persona_mapping[persona]
        non_pref_cats = [c for c in categories.keys() if c != pref_cat]
        
        # Select 20-30 items this user interacts with
        num_interacted = random.randint(20, 30)
        # Select 60% preferred category products, 40% others
        num_pref = int(num_interacted * 0.6)
        num_other = num_interacted - num_pref
        
        pref_prods = df_products[df_products['category'] == pref_cat]['id'].tolist()
        other_prods = df_products[df_products['category'] != pref_cat]['id'].tolist()
        
        interacted_prods = random.sample(pref_prods, min(num_pref, len(pref_prods))) + \
                           random.sample(other_prods, min(num_other, len(other_prods)))
        
        # Shuffle
        random.shuffle(interacted_prods)
        
        for p_id in interacted_prods:
            prod_cat = df_products[df_products['id'] == p_id]['category'].values[0]
            
            # Determine rating based on preference
            if prod_cat == pref_cat:
                rating = random.choice([4, 4, 5, 5, 5, 3]) # bias high
            else:
                rating = random.choice([1, 2, 3, 3, 4, 4]) # normal/bias low
                
            review_text = random.choice([
                "Really great product, worth the price!",
                "Satisfied with the quality and design.",
                "It works okay, but could be better.",
                "Decent product but shipping was delayed.",
                "Absolutely loved it! High quality.",
                "Terrible experience, would not recommend.",
                "Exactly as described, perfect!",
                "Decent value for money."
            ]) if rating >= 3 else random.choice([
                "Disappointed with the quality.",
                "Did not meet my expectations.",
                "Broken within a week, poor material.",
                "Not as described, returning it.",
                "Too expensive for what it offers."
            ])
            
            # Add to ratings list
            ratings_list.append({
                'user_id': u_id,
                'product_id': p_id,
                'rating': rating,
                'review': review_text
            })
            
            # Add to browsing history
            history_list.append({
                'user_id': u_id,
                'product_id': p_id
            })
            
            # Decide if they purchased it
            # High ratings imply higher chance of purchase
            purchase_chance = 0.85 if rating >= 4 else (0.4 if rating == 3 else 0.1)
            if random.random() < purchase_chance:
                # Create order
                prod_price = df_products[df_products['id'] == p_id]['price'].values[0]
                prod_discount = df_products[df_products['id'] == p_id]['discount'].values[0]
                final_price = round(prod_price * (1 - prod_discount/100.0), 2)
                quantity = random.choice([1, 1, 1, 2])
                
                total_ord_price = round(final_price * quantity, 2)
                
                orders_list.append({
                    'id': order_id_counter,
                    'user_id': u_id,
                    'total_price': total_ord_price,
                    'status': random.choice(['Completed', 'Completed', 'Processing'])
                })
                
                order_items_list.append({
                    'order_id': order_id_counter,
                    'product_id': p_id,
                    'quantity': quantity,
                    'price': final_price
                })
                order_id_counter += 1
                
            # Add to wishlist (if rated 4 or 5 but not purchased, or just random high)
            if rating >= 4 and random.random() < 0.3:
                wishlist_list.append({
                    'user_id': u_id,
                    'product_id': p_id
                })

    df_ratings = pd.DataFrame(ratings_list)
    df_ratings.to_csv(os.path.join(Config.DATASET_DIR, 'ratings.csv'), index=False)
    
    print(f"Generated {len(df_products)} products, {len(df_users)} users, {len(df_ratings)} ratings, and {len(orders_list)} orders.")

    # --- D. POPULATE SQLITE DATABASE ---
    print("Writing records to database...")
    init_db()
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Empty existing records to avoid conflicts
    cursor.execute("DELETE FROM ratings;")
    cursor.execute("DELETE FROM order_items;")
    cursor.execute("DELETE FROM orders;")
    cursor.execute("DELETE FROM wishlist;")
    cursor.execute("DELETE FROM browsing_history;")
    cursor.execute("DELETE FROM products;")
    cursor.execute("DELETE FROM users;")
    
    # Write Users
    for _, r in df_users.iterrows():
        cursor.execute("INSERT INTO users (id, username, email, password_hash, role) VALUES (?, ?, ?, ?, ?)",
                       (int(r['id']), r['username'], r['email'], r['password_hash'], r['role']))
        
    # Write Products
    for _, r in df_products.iterrows():
        cursor.execute("INSERT INTO products (id, name, description, price, category, brand, rating, discount, availability, image_url, tags) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (int(r['id']), r['name'], r['description'], float(r['price']), r['category'], r['brand'], float(r['rating']), float(r['discount']), int(r['availability']), r['image_url'], r['tags']))
        
    # Write Ratings
    for r in ratings_list:
        cursor.execute("INSERT OR IGNORE INTO ratings (user_id, product_id, rating, review) VALUES (?, ?, ?, ?)",
                       (r['user_id'], r['product_id'], r['rating'], r['review']))
        
    # Write Orders
    for r in orders_list:
        cursor.execute("INSERT INTO orders (id, user_id, total_price, status) VALUES (?, ?, ?, ?)",
                       (r['id'], r['user_id'], r['total_price'], r['status']))
        
    # Write Order Items
    for r in order_items_list:
        cursor.execute("INSERT INTO order_items (order_id, product_id, quantity, price) VALUES (?, ?, ?, ?)",
                       (r['order_id'], r['product_id'], r['quantity'], r['price']))
        
    # Write Wishlist
    for r in wishlist_list:
        cursor.execute("INSERT OR IGNORE INTO wishlist (user_id, product_id) VALUES (?, ?)",
                       (r['user_id'], r['product_id']))
        
    # Write Browsing History
    for r in history_list:
        cursor.execute("INSERT INTO browsing_history (user_id, product_id) VALUES (?, ?)",
                       (r['user_id'], r['product_id']))

    # Recalculate average ratings for products in DB based on rating entries
    cursor.execute("SELECT product_id, AVG(rating) FROM ratings GROUP BY product_id")
    avg_ratings = cursor.fetchall()
    for prod_id, avg_r in avg_ratings:
        cursor.execute("UPDATE products SET rating = ? WHERE id = ?", (round(avg_r, 1), prod_id))
        
    conn.commit()
    conn.close()
    print("Database populated successfully.")
    return df_users, df_products, df_ratings

# ==========================================================
# 2. MODEL TRAINING & PIPELINE
# ==========================================================

def train_content_based_model(df_products):
    print("Training Content-Based Filtering Model...")
    # Combine text features: Name, Description, Category, Brand, Tags
    df_products = df_products.fillna('')
    combined_content = df_products['name'] + " " + df_products['description'] + " " + \
                       df_products['category'] + " " + df_products['brand'] + " " + df_products['tags']
    
    tfidf = TfidfVectorizer(stop_words='english')
    tfidf_matrix = tfidf.fit_transform(combined_content)
    cosine_sim = cosine_similarity(tfidf_matrix, tfidf_matrix)
    
    content_model = {
        'tfidf_vectorizer': tfidf,
        'tfidf_matrix': tfidf_matrix,
        'cosine_sim': cosine_sim,
        'product_ids': df_products['id'].tolist()
    }
    
    with open(os.path.join(Config.MODEL_DIR, 'content_model.pkl'), 'wb') as f:
        pickle.dump(content_model, f)
    print("Content-based model saved.")

def train_collaborative_svd_model(df_ratings):
    print("Training Collaborative Filtering (SVD) Model...")
    if HAS_SURPRISE:
        reader = Reader(rating_scale=(1, 5))
        data = Dataset.load_from_df(df_ratings[['user_id', 'product_id', 'rating']], reader)
        trainset = data.build_full_trainset()
        
        svd = SVD(n_factors=20, lr_all=0.007, reg_all=0.02, n_epochs=30, random_state=42)
        svd.fit(trainset)
        
        with open(os.path.join(Config.MODEL_DIR, 'svd_model.pkl'), 'wb') as f:
            pickle.dump(svd, f)
        print("Surprise SVD model saved.")
    else:
        print("Surprise library not installed. Falling back to custom matrix factorization...")
        custom_cf = ml_model.CustomMF()
        custom_cf.fit(df_ratings)
        with open(os.path.join(Config.MODEL_DIR, 'svd_model.pkl'), 'wb') as f:
            pickle.dump(custom_cf, f)
        print("Custom Collaborative Filtering model saved.")

def train_deep_learning_model(df_users, df_products, df_ratings):
    print("Training Deep Learning (NCF) Model...")
    
    user_ids = df_ratings['user_id'].values
    product_ids = df_ratings['product_id'].values
    ratings = df_ratings['rating'].values
    
    num_users = int(df_users['id'].max())
    num_products = int(df_products['id'].max())
    
    model_filepath = os.path.join(Config.MODEL_DIR, 'deep_model.h5')
    
    if ml_model.HAS_TENSORFLOW:
        ncf = ml_model.create_ncf_model(num_users, num_products)
        # Train
        ncf.fit(
            x=[user_ids, product_ids],
            y=ratings,
            batch_size=16,
            epochs=15,
            validation_split=0.1,
            verbose=0
        )
        ncf.save(model_filepath)
        print("TensorFlow NCF model saved.")
    else:
        print("TensorFlow not available. Training Fallback Matrix Bias model...")
        fallback_model = ml_model.FallbackNCFModel()
        fallback_model.fit(user_ids, product_ids, ratings, epochs=15)
        fallback_model.save(model_filepath)
        print("Fallback Deep learning model saved.")

# ==========================================================
# 3. METRICS EVALUATION
# ==========================================================

def calculate_metrics(df_users, df_products, df_ratings):
    print("Calculating evaluation metrics...")
    
    # 80/20 Train-Test split
    shuffled_ratings = df_ratings.sample(frac=1, random_state=42).reset_index(drop=True)
    split_idx = int(len(shuffled_ratings) * 0.8)
    train_df = shuffled_ratings.iloc[:split_idx]
    test_df = shuffled_ratings.iloc[split_idx:]
    
    # Train test split predictions using SVD (Collaborative Filtering)
    if HAS_SURPRISE:
        reader = Reader(rating_scale=(1, 5))
        data = Dataset.load_from_df(train_df[['user_id', 'product_id', 'rating']], reader)
        trainset = data.build_full_trainset()
        eval_svd = SVD(n_factors=20, lr_all=0.007, reg_all=0.02, n_epochs=20, random_state=42)
        eval_svd.fit(trainset)
    else:
        # Load custom model fallback
        with open(os.path.join(Config.MODEL_DIR, 'svd_model.pkl'), 'rb') as f:
            eval_svd = pickle.load(f)
            
    # Predictions
    y_true = []
    y_pred = []
    for _, row in test_df.iterrows():
        u, p, r = int(row['user_id']), int(row['product_id']), float(row['rating'])
        pred = eval_svd.predict(u, p).est
        y_true.append(r)
        y_pred.append(pred)
        
    y_true = np.array(y_true)
    y_pred = np.array(y_pred)
    
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    mae = float(np.mean(np.abs(y_true - y_pred)))
    
    # Precision@K, Recall@K, NDCG@K, Coverage, Diversity, Novelty
    K = 5
    precisions = []
    recalls = []
    ndcgs = []
    
    all_product_ids = df_products['id'].tolist()
    recommended_items = set()
    
    # Create content similarity for diversity
    with open(os.path.join(Config.MODEL_DIR, 'content_model.pkl'), 'rb') as f:
        content_model = pickle.load(f)
    sim_matrix = content_model['cosine_sim']
    prod_id_to_idx = {pid: idx for idx, pid in enumerate(content_model['product_ids'])}
    
    # Compute Novelty item probabilities (Self-information: -log2(P(item_rated)))
    rating_counts = df_ratings['product_id'].value_counts()
    total_ratings = len(df_ratings)
    item_novelty = {pid: -np.log2(rating_counts.get(pid, 1) / total_ratings) for pid in all_product_ids}
    
    diversities = []
    novelties = []
    
    # Test on a subset of 30 users to evaluate ranking metrics
    eval_users = df_ratings['user_id'].unique()[:30]
    for uid in eval_users:
        # 1. Get true rated items in test set
        user_test = test_df[test_df['user_id'] == uid]
        if len(user_test) == 0:
            continue
            
        true_likes = set(user_test[user_test['rating'] >= 3.5]['product_id'].tolist())
        
        # Predict ratings for all unrated products in training
        user_train_rated = set(train_df[train_df['user_id'] == uid]['product_id'].tolist())
        candidates = [pid for pid in all_product_ids if pid not in user_train_rated]
        
        preds = []
        for pid in candidates:
            preds.append((pid, eval_svd.predict(uid, pid).est))
            
        # Top-K recommendations
        preds.sort(key=lambda x: x[1], reverse=True)
        top_k = [x[0] for x in preds[:K]]
        
        # Track items recommended for Coverage
        for item in top_k:
            recommended_items.add(item)
            
        # Precision@K / Recall@K
        hits = len(true_likes.intersection(top_k))
        precisions.append(hits / K)
        recalls.append(hits / len(true_likes) if len(true_likes) > 0 else 0)
        
        # NDCG@K
        dcg = 0.0
        for i, item in enumerate(top_k):
            rel = 1.0 if item in true_likes else 0.0
            dcg += rel / np.log2(i + 2)
            
        idcg = 0.0
        # Ideal order: hits first
        ideal_hits = min(len(true_likes), K)
        for i in range(ideal_hits):
            idcg += 1.0 / np.log2(i + 2)
            
        ndcgs.append(dcg / idcg if idcg > 0 else 0.0)
        
        # Diversity (Avg pairwise distance between items)
        if len(top_k) > 1:
            div_score = 0.0
            pairs = 0
            for i in range(len(top_k)):
                for j in range(i+1, len(top_k)):
                    item_a, item_b = top_k[i], top_k[j]
                    idx_a = prod_id_to_idx.get(item_a)
                    idx_b = prod_id_to_idx.get(item_b)
                    if idx_a is not None and idx_b is not None:
                        # distance = 1 - similarity
                        div_score += (1.0 - sim_matrix[idx_a, idx_b])
                        pairs += 1
            diversities.append(div_score / pairs if pairs > 0 else 0.0)
            
        # Novelty (mean novelty score of recommended items)
        novelties.append(np.mean([item_novelty.get(pid, 0.0) for pid in top_k]))

    metrics = {
        'RMSE': round(rmse, 4),
        'MAE': round(mae, 4),
        'Precision_K': round(float(np.mean(precisions)), 4),
        'Recall_K': round(float(np.mean(recalls)), 4),
        'NDCG_K': round(float(np.mean(ndcgs)), 4),
        'Coverage': round(len(recommended_items) / len(all_product_ids), 4),
        'Diversity': round(float(np.mean(diversities)), 4) if diversities else 0.5,
        'Novelty': round(float(np.mean(novelties)), 4) if novelties else 4.0
    }
    
    with open(os.path.join(Config.MODEL_DIR, 'metrics.json'), 'w') as f:
        json.dump(metrics, f, indent=4)
        
    print("Metrics compiled and saved: ", metrics)

def train_all():
    # Step 1: Generate or load data
    users, products, ratings = generate_synthetic_data()
    
    # Step 2: Train models
    train_content_based_model(products)
    train_collaborative_svd_model(ratings)
    train_deep_learning_model(users, products, ratings)
    
    # Step 3: Evaluate
    calculate_metrics(users, products, ratings)
    
    print("Full training pipeline completed successfully!")

if __name__ == '__main__':
    train_all()
