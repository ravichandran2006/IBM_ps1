# utils/file_processors.py - FULLY FIXED VERSION

import PyPDF2
import fitz  # PyMuPDF
from PIL import Image
import pytesseract
import pandas as pd
import cv2
import numpy as np
import streamlit as st
from pathlib import Path
from typing import Dict, Any, Union
from config.settings import settings


class FileProcessor:
    def __init__(self):
        # Set Tesseract path if specified
        if hasattr(settings, 'TESSERACT_CMD') and settings.TESSERACT_CMD and settings.TESSERACT_CMD != "tesseract":
            pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
        else:
            # Best-effort auto-discovery on Windows
            try:
                import platform
                if platform.system().lower() == 'windows':
                    from pathlib import Path
                    possible_paths = [
                        Path(r"C:\\Program Files\\Tesseract-OCR\\tesseract.exe"),
                        Path(r"C:\\Program Files (x86)\\Tesseract-OCR\\tesseract.exe"),
                        Path.home() / r"AppData\\Local\\Programs\\Tesseract-OCR\\tesseract.exe",
                    ]
                    for p in possible_paths:
                        if p.exists():
                            pytesseract.pytesseract.tesseract_cmd = str(p)
                            break
            except Exception:
                pass

    def process_file(self, file_path: Union[str, Path]) -> Dict[str, Any]:
        """Process file based on its type and extract content"""
        # FIXED: Handle both str and Path inputs
        if isinstance(file_path, str):
            file_path = Path(file_path)
        
        file_extension = file_path.suffix.lower()

        try:
            if file_extension == '.pdf':
                return self.process_pdf(file_path)
            elif file_extension in ['.jpg', '.jpeg', '.png', '.bmp']:
                return self.process_image(file_path)
            elif file_extension in ['.csv', '.xlsx', '.xls']:
                return self.process_spreadsheet(file_path)
            else:
                return {
                    "success": False,
                    "error": f"Unsupported file type: {file_extension}"
                }
        except Exception as e:
            return {
                "success": False,
                "error": f"File processing failed: {str(e)}"
            }

    def process_pdf(self, file_path: Path) -> Dict[str, Any]:
        """Extract text from PDF file"""
        try:
            # Method 1: Try PyMuPDF (fitz) first - better for complex layouts
            doc = fitz.open(str(file_path))
            text_content = ""
            page_count = doc.page_count

            for page_num in range(page_count):
                page = doc[page_num]
                # FIXED: Use correct PyMuPDF method
                try:
                    text = page.get_text("text")# type: ignore  # v1.23+
                except (AttributeError, TypeError):
                    try:
                        text = page.get_text()# type: ignore    # v1.18-1.22
                    except (AttributeError, TypeError):
                        try:
                            text = page.getText()# type: ignore # Legacy versions
                        except (AttributeError, TypeError):
                            # Fallback method for any version
                            text_blocks = page.get_text_blocks()# type: ignore
                            text = "\n".join([block[4] for block in text_blocks if len(block) > 4])
                text_content += f"\n--- Page {page_num + 1} ---\n{text}\n"

            doc.close()

            if text_content.strip():
                return {
                    "success": True,
                    "content": text_content,
                    "method": "PyMuPDF",
                    "pages": page_count
                }

            # Method 2: Fallback to PyPDF2
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                text_content = ""

                for page_num, page in enumerate(pdf_reader.pages):
                    text = page.extract_text()
                    text_content += f"\n--- Page {page_num + 1} ---\n{text}\n"

                return {
                    "success": True,
                    "content": text_content,
                    "method": "PyPDF2",
                    "pages": len(pdf_reader.pages)
                }

        except Exception as e:
            return {
                "success": False,
                "error": f"PDF processing failed: {str(e)}"
            }

    def process_image(self, file_path: Path) -> Dict[str, Any]:
        """Extract text from image using OCR"""
        try:
            # Load image
            image = Image.open(file_path)

            # Convert to numpy array for preprocessing
            img_array = np.array(image)

            # Preprocess image for better OCR
            processed_img = self.preprocess_image_for_ocr(img_array)

            # Perform OCR - FIXED: Escape special characters properly
            custom_config = r'--oem 3 --psm 6 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.,()[]/:-%<>='
            try:
                extracted_text = pytesseract.image_to_string(processed_img, config=custom_config)
            except OSError as e:
                # Handle Windows elevation requirement issues explicitly
                if hasattr(e, 'winerror') and getattr(e, 'winerror') == 740:  # type: ignore[attr-defined]
                    return {
                        "success": False,
                        "error": "Tesseract requires elevation (WinError 740). Set settings.TESSERACT_CMD to a valid tesseract.exe path or run Streamlit with sufficient permissions."
                    }
                raise

            # Clean up extracted text
            cleaned_text = self.clean_ocr_text(extracted_text)

            return {
                "success": True,
                "content": cleaned_text,
                "method": "Tesseract OCR",
                "image_size": f"{image.width}x{image.height}",
                "confidence": self.calculate_ocr_confidence(extracted_text)
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"Image OCR failed: {str(e)}"
            }

    def preprocess_image_for_ocr(self, img_array: np.ndarray) -> np.ndarray:
        """Preprocess image for better OCR results"""
        # Convert to grayscale if needed
        if len(img_array.shape) == 3:
            gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
        else:
            gray = img_array

        # Apply CLAHE (Contrast Limited Adaptive Histogram Equalization)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)

        # Denoise
        denoised = cv2.fastNlMeansDenoising(enhanced)

        # Apply threshold
        _, thresh = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        return thresh

    def clean_ocr_text(self, raw_text: str) -> str:
        """Clean and format OCR extracted text"""
        import re

        # Remove excessive whitespace
        cleaned = re.sub(r'\s+', ' ', raw_text)

        # Remove non-printable characters
        cleaned = re.sub(r'[^\x20-\x7E\n]', '', cleaned)

        # Fix common OCR errors in medical reports
        replacements = {
            r'\bO\b': '0',  # Replace standalone O with 0
            r'\bl\b': '1',  # Replace standalone l with 1
            r'(\d)\s+(\d)': r'\1\2',  # Remove spaces within numbers
        }

        for pattern, replacement in replacements.items():
            cleaned = re.sub(pattern, replacement, cleaned)

        return cleaned.strip()

    def calculate_ocr_confidence(self, text: str) -> int:
        """Calculate OCR confidence score based on text quality"""
        if not text:
            return 0

        # Simple heuristic based on text characteristics
        total_chars = len(text)
        alpha_chars = sum(c.isalpha() for c in text)
        digit_chars = sum(c.isdigit() for c in text)

        if total_chars == 0:
            return 0

        # Higher confidence if good mix of letters and numbers
        alpha_ratio = alpha_chars / total_chars
        digit_ratio = digit_chars / total_chars

        if 0.3 <= alpha_ratio <= 0.8 and digit_ratio > 0.1:
            return min(100, int(80 + (alpha_ratio * 20)))
        else:
            return min(100, int(50 + (alpha_ratio * 30)))

    def process_spreadsheet(self, file_path: Path) -> Dict[str, Any]:
        """Process CSV or Excel spreadsheet"""
        try:
            file_extension = file_path.suffix.lower()

            if file_extension == '.csv':
                df = pd.read_csv(file_path)
            else:  # Excel files
                df = pd.read_excel(file_path)

            # Convert to structured text format
            structured_text = self.dataframe_to_medical_text(df)

            return {
                "success": True,
                "content": structured_text,
                "method": "Pandas",
                "rows": len(df),
                "columns": len(df.columns),
                "column_names": list(df.columns)
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"Spreadsheet processing failed: {str(e)}"
            }

    def dataframe_to_medical_text(self, df: pd.DataFrame) -> str:
        """Convert DataFrame to medical report text format"""
        text_lines = ["LABORATORY RESULTS:\n"]

        # Try to identify common medical report columns
        possible_test_cols = ['test_name', 'test', 'parameter', 'investigation']
        possible_value_cols = ['value', 'result', 'reading']
        possible_unit_cols = ['unit', 'units', 'measurement']
        possible_range_cols = ['normal_range', 'reference_range', 'range', 'normal']

        test_col = None
        value_col = None
        unit_col = None
        range_col = None

        # Find matching columns (case insensitive)
        df_cols_lower = [col.lower() for col in df.columns]

        for col in possible_test_cols:
            if col in df_cols_lower:
                test_col = df.columns[df_cols_lower.index(col)]
                break

        for col in possible_value_cols:
            if col in df_cols_lower:
                value_col = df.columns[df_cols_lower.index(col)]
                break

        for col in possible_unit_cols:
            if col in df_cols_lower:
                unit_col = df.columns[df_cols_lower.index(col)]
                break

        for col in possible_range_cols:
            if col in df_cols_lower:
                range_col = df.columns[df_cols_lower.index(col)]
                break

        # Generate text based on identified columns
        for _, row in df.iterrows():
            if test_col and value_col:
                test_name = str(row[test_col])
                value = str(row[value_col])
                unit = str(row[unit_col]) if unit_col else ""
                normal_range = str(row[range_col]) if range_col else ""

                text_lines.append(f"Test Name: {test_name}")
                text_lines.append(f"Value: {value} {unit}".strip())
                if normal_range and normal_range != 'nan':
                    text_lines.append(f"Normal Range: {normal_range}")
                text_lines.append("")
            else:
                # Fallback: use all columns
                for col in df.columns:
                    text_lines.append(f"{col}: {row[col]}")
                text_lines.append("")

        return "\n".join(text_lines)


# Global file processor instance
file_processor = FileProcessor()