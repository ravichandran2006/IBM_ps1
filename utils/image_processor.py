import numpy as np
import cv2
from PIL import Image
import pytesseract
from typing import Dict, Any, Tuple, List
import re

class ImageProcessor:
    @staticmethod
    def preprocess_image(image: np.ndarray) -> List[np.ndarray]:
        """Apply multiple preprocessing techniques to improve OCR quality."""
        preprocessed = []
        
        # Convert to grayscale if color image
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        else:
            gray = image.copy()
        
        # Basic preprocessing
        preprocessed.append(gray)  # Original grayscale
        
        # Otsu's thresholding
        _, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        preprocessed.append(otsu)
        
        # Adaptive thresholding
        adaptive = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
        preprocessed.append(adaptive)
        
        # Denoising
        denoised = cv2.fastNlMeansDenoising(gray)
        preprocessed.append(denoised)
        
        # Contrast enhancement
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
        enhanced = clahe.apply(gray)
        preprocessed.append(enhanced)
        
        return preprocessed

    @staticmethod
    def detect_table_structure(image: np.ndarray) -> Tuple[List[int], List[int]]:
        """Detect potential table structure in the image."""
        # Get horizontal and vertical lines
        horizontal = np.copy(image)
        vertical = np.copy(image)
        
        # Specify size on horizontal axis
        cols = horizontal.shape[1]
        horizontal_size = cols // 30
        
        # Specify size on vertical axis
        rows = vertical.shape[0]
        vertical_size = rows // 30
        
        # Create structure elements
        horizontalStructure = cv2.getStructuringElement(cv2.MORPH_RECT, (horizontal_size, 1))
        verticalStructure = cv2.getStructuringElement(cv2.MORPH_RECT, (1, vertical_size))
        
        # Apply morphology operations
        horizontal = cv2.erode(horizontal, horizontalStructure)
        horizontal = cv2.dilate(horizontal, horizontalStructure)
        
        vertical = cv2.erode(vertical, verticalStructure)
        vertical = cv2.dilate(vertical, verticalStructure)
        
        # Find contours
        contours_h, _ = cv2.findContours(horizontal, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contours_v, _ = cv2.findContours(vertical, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Get row and column positions
        rows_pos = sorted(set(int(cnt[0][0][1]) for cnt in contours_h))
        cols_pos = sorted(set(int(cnt[0][0][0]) for cnt in contours_v))
        
        return rows_pos, cols_pos

    @staticmethod
    def extract_text_from_region(image: np.ndarray, x: int, y: int, w: int, h: int) -> str:
        """Extract text from a specific region in the image."""
        region = image[y:y+h, x:x+w]
        custom_config = r'--oem 3 --psm 6 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.,()[]/:-%<>'
        return pytesseract.image_to_string(region, config=custom_config).strip()

    @staticmethod
    def is_text_likely_medication(text: str) -> bool:
        """Check if the extracted text likely contains medication information."""
        # Common medication-related keywords and patterns
        med_patterns = [
            r'\d+\s*mg',  # Dosage in mg
            r'\d+\s*mcg',  # Dosage in mcg
            r'\b(tablet|capsule|pill)\b',  # Common forms
            r'\b(OD|BD|TID|QID)\b',  # Common frequency abbreviations
            r'\b(daily|twice|thrice)\b',  # Frequency words
            r'\b(oral|inject|inhale)\b',  # Administration routes
            r'\b(take|use|apply)\b',  # Administration verbs
        ]
        
        text_lower = text.lower()
        return any(re.search(pattern, text_lower, re.IGNORECASE) for pattern in med_patterns)

    def process_prescription_image(self, image: np.ndarray) -> Dict[str, Any]:
        """Process a prescription image and extract structured information."""
        result = {
            "success": False,
            "content": "",
            "structured_data": [],
            "method": "Enhanced OCR",
            "confidence": 0.0
        }
        
        try:
            # Apply multiple preprocessing techniques
            preprocessed_images = self.preprocess_image(image)
            
            # Try to detect table structure
            rows_pos, cols_pos = self.detect_table_structure(preprocessed_images[0])
            
            all_text = []
            structured_data = []
            
            if len(rows_pos) > 1 and len(cols_pos) > 1:
                # Process as table
                for i in range(len(rows_pos) - 1):
                    row_data = []
                    for j in range(len(cols_pos) - 1):
                        x = cols_pos[j]
                        y = rows_pos[i]
                        w = cols_pos[j+1] - x
                        h = rows_pos[i+1] - y
                        
                        # Try each preprocessing variant
                        best_text = ""
                        for img in preprocessed_images:
                            text = self.extract_text_from_region(img, x, y, w, h)
                            if len(text) > len(best_text):
                                best_text = text
                        
                        row_data.append(best_text)
                    structured_data.append(row_data)
                    all_text.append(" | ".join(row_data))
            
            # Process as regular text if no table structure found or as backup
            if not all_text:
                for img in preprocessed_images:
                    text = pytesseract.image_to_string(img)
                    if self.is_text_likely_medication(text):
                        all_text.append(text)
            
            # Combine results, prioritizing text with medication-related content
            combined_text = "\n".join(all_text)
            
            result.update({
                "success": True,
                "content": combined_text,
                "structured_data": structured_data if structured_data else None,
                "method": "Enhanced OCR with Table Detection" if structured_data else "Enhanced OCR",
                "confidence": 0.8 if structured_data else 0.6
            })
            
        except Exception as e:
            result.update({
                "success": False,
                "error": str(e)
            })
        
        return result