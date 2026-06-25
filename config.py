import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-12345-recommendation-system-secret')
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    
    # Paths
    DATABASE_PATH = os.path.join(BASE_DIR, 'instance', 'database.db')
    MODEL_DIR = os.path.join(BASE_DIR, 'models')
    DATASET_DIR = os.path.join(BASE_DIR, 'dataset')
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'images', 'uploads')
    
    # Ensure standard directories exist on load
    @classmethod
    def init_app(cls):
        for directory in [os.path.dirname(cls.DATABASE_PATH), cls.MODEL_DIR, cls.DATASET_DIR, cls.UPLOAD_FOLDER]:
            os.makedirs(directory, exist_ok=True)
