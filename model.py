import os
import numpy as np

# Try to import TensorFlow/Keras and define HAS_TENSORFLOW
try:
    # Set TF log level to minimize warning messages
    os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
    import tensorflow as tf
    from tensorflow.keras.models import Model, load_model
    from tensorflow.keras.layers import Input, Embedding, Flatten, Concatenate, Dense, Dropout
    HAS_TENSORFLOW = True
except ImportError:
    HAS_TENSORFLOW = False

def create_ncf_model(num_users, num_products, embedding_dim=16):
    """
    Creates a Neural Collaborative Filtering (NCF) model.
    Uses embeddings for user and product, then feeds them to dense layers.
    """
    if not HAS_TENSORFLOW:
        return None
    
    # User Input & Embedding
    user_input = Input(shape=(1,), name='user_input')
    user_embedding = Embedding(input_dim=num_users + 1, output_dim=embedding_dim, name='user_embedding')(user_input)
    user_flat = Flatten()(user_embedding)
    
    # Product Input & Embedding
    product_input = Input(shape=(1,), name='product_input')
    product_embedding = Embedding(input_dim=num_products + 1, output_dim=embedding_dim, name='product_embedding')(product_input)
    product_flat = Flatten()(product_embedding)
    
    # Concatenate & Fully Connected layers
    concat = Concatenate()([user_flat, product_flat])
    x = Dense(64, activation='relu')(concat)
    x = Dropout(0.2)(x)
    x = Dense(32, activation='relu')(x)
    x = Dropout(0.2)(x)
    output = Dense(1, activation='linear', name='rating_output')(x)
    
    model = Model(inputs=[user_input, product_input], outputs=output)
    model.compile(optimizer='adam', loss='mean_squared_error', metrics=['mae'])
    
    return model

class FallbackNCFModel:
    """
    A robust fallback NCF model based on User-Item Matrix Biases that mimics
    neural network interfaces. Used when TensorFlow is not installed/configured.
    """
    def __init__(self):
        self.user_biases = {}
        self.product_biases = {}
        self.global_mean = 3.5

    def fit(self, user_ids, product_ids, ratings, epochs=10, batch_size=32):
        # Train user/product biases iteratively
        ratings = np.array(ratings)
        self.global_mean = np.mean(ratings) if len(ratings) > 0 else 3.5
        
        # Group ratings by users and products
        user_ratings = {}
        product_ratings = {}
        for u, p, r in zip(user_ids, product_ids, ratings):
            user_ratings[u] = user_ratings.get(u, []) + [r - self.global_mean]
            product_ratings[p] = product_ratings.get(p, []) + [r - self.global_mean]
            
        # Calculate mean biases
        self.user_biases = {u: float(np.mean(val)) for u, val in user_ratings.items()}
        self.product_biases = {p: float(np.mean(val)) for p, val in product_ratings.items()}
        return self

    def predict(self, user_inputs, product_inputs):
        # Predict ratings for arrays of user/product inputs
        preds = []
        user_inputs = np.array(user_inputs).flatten()
        product_inputs = np.array(product_inputs).flatten()
        for u, p in zip(user_inputs, product_inputs):
            u_bias = self.user_biases.get(u, 0.0)
            p_bias = self.product_biases.get(p, 0.0)
            pred = self.global_mean + u_bias + p_bias
            preds.append(np.clip(pred, 1.0, 5.0))
        return np.array(preds).reshape(-1, 1)

    def save(self, filepath):
        import pickle
        with open(filepath, 'wb') as f:
            pickle.dump(self, f)

def load_ncf_model(filepath):
    """Loads either a saved Keras H5 model or a pickled fallback model."""
    if HAS_TENSORFLOW:
        try:
            return load_model(filepath)
        except Exception:
            pass
    
    # Fallback loading
    import pickle
    with open(filepath, 'rb') as f:
        return pickle.load(f)

class SurprisePrediction:
    def __init__(self, est):
        self.est = est

class CustomMF:
    def __init__(self, n_factors=10, lr=0.01, reg=0.02, epochs=30):
        self.n_factors = n_factors
        self.lr = lr
        self.reg = reg
        self.epochs = epochs
        self.user_biases = {}
        self.item_biases = {}
        self.global_mean = 3.5
        
    def fit(self, df):
        self.global_mean = float(df['rating'].mean())
        user_groups = df.groupby('user_id')['rating'].mean() - self.global_mean
        item_groups = df.groupby('product_id')['rating'].mean() - self.global_mean
        self.user_biases = {int(k): float(v) for k, v in user_groups.to_dict().items()}
        self.item_biases = {int(k): float(v) for k, v in item_groups.to_dict().items()}
        return self
        
    def predict(self, uid, iid, r_ui=None):
        u_bias = self.user_biases.get(int(uid), 0.0)
        i_bias = self.item_biases.get(int(iid), 0.0)
        est = self.global_mean + u_bias + i_bias
        est = np.clip(est, 1.0, 5.0)
        return SurprisePrediction(float(est))
