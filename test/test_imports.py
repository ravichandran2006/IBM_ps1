#!/usr/bin/env python3
"""Test script to verify all imports work correctly"""

def test_imports():
    try:
        print("Testing core imports...")
        import streamlit as st
        import pandas as pd
        import numpy as np
        print("✅ Core packages OK")
        
        print("Testing database imports...")
        import sqlalchemy
        from sqlalchemy.orm import Session
        import bcrypt
        print("✅ Database packages OK")
        
        print("Testing file processing imports...")
        import PyPDF2
        import fitz
        from PIL import Image
        import pytesseract
        import cv2
        print("✅ File processing packages OK")
        
        print("Testing utilities...")
        import requests
        from dotenv import load_dotenv
        print("✅ Utility packages OK")
        
        print("Testing typing...")
        from typing import Dict, Any, List, Optional
        print("✅ Typing imports OK")
        
        print("\n🎉 All imports successful! Your environment is ready.")
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("Please install missing packages using: pip install -r requirements.txt")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")

if __name__ == "__main__":
    test_imports()
