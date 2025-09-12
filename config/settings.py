import os
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables
load_dotenv()

class Settings:
    # 🆕 Google AI Configuration (FREE)
    GOOGLE_AI_API_KEY = os.getenv("GOOGLE_AI_API_KEY")
    GOOGLE_AI_MODEL = "gemini-2.0-flash-exp"  # Latest free model
    
    # Database Configuration
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///healthcare_ai.db")
    
    # Security
    SECRET_KEY = os.getenv("SECRET_KEY", "default_secret_key_change_this")
    
    # File Upload Configuration
    MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "50"))
    ALLOWED_EXTENSIONS = os.getenv("ALLOWED_EXTENSIONS", "pdf,jpg,jpeg,png,csv,xlsx,xls").split(",")
    UPLOAD_DIR = Path("uploads")
    
    # Tesseract Configuration
    TESSERACT_CMD = os.getenv("TESSERACT_CMD", "tesseract")  # For OCR
    
    # 🔄 AI Configuration - Google AI models only
    AI_MODELS = {
        "primary": "gemini-2.0-flash-exp",      # FREE Google AI model
        "fallback": "gemini-1.5-flash",         # FREE backup model
        "reasoning": "gemini-2.0-flash-thinking"  # FREE reasoning model
    }
    
    # 🆕 Google AI specific settings
    GOOGLE_AI_SETTINGS = {
        "temperature": 0.1,          # Low for medical accuracy
        "max_output_tokens": 8192,   # Generous token limit
        "top_p": 0.9,
        "top_k": 40
    }
    
    # Create upload directory
    UPLOAD_DIR.mkdir(exist_ok=True)

# Global settings instance
settings = Settings()
