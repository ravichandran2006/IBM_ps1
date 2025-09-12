import os
import hashlib
from pathlib import Path
from typing import Dict, Any

def format_file_size(size_bytes: int) -> str:
    """Format file size in human readable format"""
    if size_bytes == 0:
        return "0 B"
    
    size_names = ["B", "KB", "MB", "GB"]
    i = 0
    size_float = float(size_bytes)  # FIXED: Convert to float first
    while size_float >= 1024.0 and i < len(size_names) - 1:
        size_float /= 1024.0
        i += 1
    
    return f"{size_float:.1f} {size_names[i]}"

def get_app_version() -> str:
    """Get application version"""
    return "1.0.0"

def generate_file_hash(file_path: str) -> str:
    """Generate MD5 hash of file for deduplication"""
    hash_md5 = hashlib.md5()
    try:
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    except:
        return ""

def sanitize_filename(filename: str) -> str:
    """Sanitize filename for safe storage"""
    import re
    # Remove or replace unsafe characters
    filename = re.sub(r'[^\w\s\-_\.]', '', filename)
    # Replace spaces with underscores
    filename = re.sub(r'\s+', '_', filename)
    return filename[:100]  # Limit length

def validate_medical_report(content: str) -> Dict[str, Any]:
    """Basic validation to check if content looks like a medical report"""
    medical_keywords = [
        'hemoglobin', 'cholesterol', 'glucose', 'creatinine', 'wbc', 'rbc',
        'platelet', 'hba1c', 'thyroid', 'liver', 'kidney', 'blood', 'serum',
        'test', 'result', 'normal', 'range', 'mg/dl', 'g/dl', 'laboratory'
    ]
    
    content_lower = content.lower()
    matches = sum(1 for keyword in medical_keywords if keyword in content_lower)
    
    confidence = min(100, (matches / len(medical_keywords)) * 100)
    
    return {
        'is_medical_report': confidence > 20,
        'confidence': confidence,
        'matched_keywords': matches,
        'total_keywords': len(medical_keywords)
    }
