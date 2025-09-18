import re
import difflib
from typing import List, Dict, Optional, Any
import numpy as np
from utils.drug_knowledge_base import get_display_name

class PrescriptionNLP:
    def __init__(self):
        self._initialize_patterns()

    def _initialize_patterns(self):
        self._dosage_pattern = re.compile(
            r"(?P<name>[A-Za-z][A-Za-z0-9\- ]+?)\s+"  # Drug name (non-greedy match)
            r"(?P<strength>\d{1,5})\s*(?:mg|mcg|g)\b\s*"  # Strength with units
            r"(?P<freq>(?:OD|BD|TID|QID|QD|BID|once daily|twice daily|three times daily|four times daily|q\d{1,2}h|every \d{1,2} hours?))\s*"  # Frequency
            r"(?:for\s+(?P<duration>\d+)\s*(?:days?|weeks?|months?))?\s*"  # Duration
            r"(?:take\s+)?(?:(?P<dose>\d+)\s+(?:tablet|capsule|pill))?\s*"  # Dosage form
            r"(?:(?:before|after|with)\s+(?:food|meals?))?",  # Timing relative to food
            re.IGNORECASE
        )

        self._strength_pattern = re.compile(
            r"(?P<strength>\d{1,5})\s*(?:mg|mcg|g)\b",
            re.IGNORECASE
        )

        self._drug_name_pattern = re.compile(r"^[A-Za-z][A-Za-z\- ]{2,}$")

        self._timing_patterns = [
            (re.compile(r"\b(morning|evening|afternoon|night|bedtime)\b", re.IGNORECASE), 1),
            (re.compile(r"\b(twice daily|BD|BID)\b", re.IGNORECASE), 2),
            (re.compile(r"\b(three times daily|TID)\b", re.IGNORECASE), 3),
            (re.compile(r"\b(four times daily|QID)\b", re.IGNORECASE), 4),
            (re.compile(r"\b(once daily|OD|QD)\b", re.IGNORECASE), 1),
            (re.compile(r"\bq(\d{1,2})h\b", re.IGNORECASE), lambda x: 24 / int(x.group(1)) if x else None),
            (re.compile(r"\bevery (\d{1,2}) hours?\b", re.IGNORECASE), lambda x: 24 / int(x.group(1)) if x else None),
        ]

        self._duration_pattern = re.compile(
            r"(?:for|x)\s*(?P<value>\d+)\s*(?P<unit>days?|weeks?|months?)",
            re.IGNORECASE
        )

        self._vitals_patterns = {
            "weight": re.compile(r"(?:weight|wt)[:\s]*(?P<value>\d{2,3})(?:\s*kg)?", re.IGNORECASE),
            "height": re.compile(r"(?:height|ht)[:\s]*(?P<value>\d{2,3})(?:\s*cm)?", re.IGNORECASE),
            "bp": re.compile(r"(?:blood pressure|bp)[:\s]*(?P<systolic>\d{2,3})/(?P<diastolic>\d{2,3})", re.IGNORECASE),
            "temp": re.compile(r"(?:temperature|temp)[:\s]*(?P<value>3[6-9](?:\.\d)?|\d{2}\.\d)(?:\s*°?C)?", re.IGNORECASE),
            "pulse": re.compile(r"(?:pulse|heart rate|hr)[:\s]*(?P<value>\d{2,3})(?:\s*bpm)?", re.IGNORECASE),
        }

        self._age_patterns = [
            re.compile(r"\b(?:age|aged?)[:\s]*(?P<years>\d{1,3})\s*(?:years?|yrs?|y/o)?\b", re.IGNORECASE),
            re.compile(r"\b(?P<years>\d{1,3})\s*(?:years?|yrs?|y/o)\s*(?:old)?\b", re.IGNORECASE),
            re.compile(r"\b/\s*(?P<years>\d{1,3})\s*(?:y|yr|yrs)\b", re.IGNORECASE),
        ]

    def _extract_frequency(self, text: str) -> Optional[float]:
        """Extract frequency per day from text using AI pattern matching."""
        for pattern, value in self._timing_patterns:
            match = pattern.search(text)
            if match:
                if callable(value):
                    return value(match)
                return float(value)
        return None

    def _extract_duration_days(self, text: str) -> Optional[int]:
        """Extract duration in days from text."""
        match = self._duration_pattern.search(text)
        if not match:
            return None
        
        value = int(match.group("value"))
        unit = match.group("unit").lower()
        
        if "month" in unit:
            return value * 30
        elif "week" in unit:
            return value * 7
        else:  # days
            return value

    def parse_prescription_text(self, text: str) -> List[Dict[str, Any]]:
        """Extract medication information from prescription text using AI-based analysis."""
        items: List[Dict[str, Any]] = []
        if not text:
            return items

        # Context-aware text processing
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        context_window = 3  # Number of lines to consider for context

        for idx, line in enumerate(lines):
            # Get surrounding context
            start_idx = max(0, idx - context_window)
            end_idx = min(len(lines), idx + context_window + 1)
            context = " ".join(lines[start_idx:end_idx])

            # Direct pattern matching with context
            match = self._dosage_pattern.search(context)
            if match:
                name = match.group("name").strip().lower()
                freq_value = self._extract_frequency(context)
                duration = self._extract_duration_days(context)
                
                items.append({
                    "raw_name": name,
                    "strength_mg": int(match.group("strength")) if match.group("strength") else None,
                    "frequency_per_day": freq_value,
                    "dose_per_intake": int(match.group("dose")) if match.group("dose") else 1,
                    "duration_days": duration,
                })
                continue

            # Smart pattern detection for tabular data
            strength_match = self._strength_pattern.search(line)
            if strength_match:
                # Look for drug name in context
                for context_line in lines[start_idx:end_idx]:
                    if self._drug_name_pattern.match(context_line) and "mg" not in context_line.lower():
                        items.append({
                            "raw_name": context_line.lower(),
                            "strength_mg": int(strength_match.group("strength")),
                            "frequency_per_day": self._extract_frequency(context),
                            "dose_per_intake": 1,
                            "duration_days": self._extract_duration_days(context),
                        })
                        break

        # Knowledge base guided extraction
        try:
            from utils.drug_knowledge_base import get_known_drugs
            known_drugs = get_known_drugs()
            
            # Smart drug name detection with fuzzy matching
            text_lower = text.lower()
            for drug in known_drugs:
                drug_lower = drug.lower()
                similarity_threshold = 0.8
                
                # Use fuzzy matching for drug name detection
                words = text_lower.split()
                for i, word in enumerate(words):
                    if difflib.SequenceMatch(None, word, drug_lower).ratio() > similarity_threshold:
                        # Get surrounding context
                        context_start = max(0, i - 5)
                        context_end = min(len(words), i + 6)
                        context = " ".join(words[context_start:context_end])
                        
                        # Extract information from context
                        strength_match = self._strength_pattern.search(context)
                        freq_value = self._extract_frequency(context)
                        duration = self._extract_duration_days(context)
                        
                        items.append({
                            "raw_name": drug_lower,
                            "strength_mg": int(strength_match.group("strength")) if strength_match else None,
                            "frequency_per_day": freq_value,
                            "dose_per_intake": 1,
                            "duration_days": duration,
                        })
        except Exception:
            pass

        # Deduplicate and validate results
        seen = set()
        unique_items = []
        for item in items:
            key = (item["raw_name"], item.get("strength_mg"))
            if key not in seen:
                seen.add(key)
                unique_items.append(item)
        
        return unique_items

    def parse_patient_vitals(self, text: str) -> Dict[str, Any]:
        """Extract patient vital signs from text using AI pattern matching."""
        vitals = {}
        
        for key, pattern in self._vitals_patterns.items():
            match = pattern.search(text)
            if match:
                try:
                    if key == "bp":
                        vitals["blood_pressure"] = {
                            "systolic": int(match.group("systolic")),
                            "diastolic": int(match.group("diastolic"))
                        }
                    else:
                        vitals[f"{key}_value"] = float(match.group("value"))
                except (ValueError, TypeError):
                    continue
        
        return vitals

    def parse_patient_age(self, text: str) -> Optional[int]:
        """Extract patient age from text using AI pattern matching."""
        for pattern in self._age_patterns:
            match = pattern.search(text)
            if match:
                try:
                    age = int(match.group("years"))
                    if 0 <= age <= 120:  # Basic sanity check
                        return age
                except (ValueError, TypeError):
                    continue
        return None

    def normalize_medications(self, extracted: List[Dict[str, Any]], known_drugs: List[str]) -> List[Dict[str, Any]]:
        """Normalize and validate extracted medication information using AI-based matching."""
        normalized = []
        
        for med in extracted:
            name = med.get("raw_name", "").lower().strip()
            if not name:
                continue
                
            # Use fuzzy matching to find the best drug match
            matches = difflib.get_close_matches(name, known_drugs, n=1, cutoff=0.8)
            if matches:
                normalized_name = matches[0]
                normalized.append({
                    "name": normalized_name,
                    "name_display": get_display_name(normalized_name),
                    "strength_mg": med.get("strength_mg"),
                    "dose_per_intake": med.get("dose_per_intake", 1),
                    "frequency_per_day": med.get("frequency_per_day"),
                    "duration_days": med.get("duration_days"),
                })
        
        return normalized

# Create a global instance for easy access
nlp_processor = PrescriptionNLP()

# Export the functions to maintain compatibility
def parse_prescription_text(text: str) -> List[Dict[str, Any]]:
    return nlp_processor.parse_prescription_text(text)

def parse_patient_vitals(text: str) -> Dict[str, Any]:
    return nlp_processor.parse_patient_vitals(text)

def parse_patient_age(text: str) -> Optional[int]:
    return nlp_processor.parse_patient_age(text)

def normalize_medications(extracted: List[Dict[str, Any]], known_drugs: List[str]) -> List[Dict[str, Any]]:
    return nlp_processor.normalize_medications(extracted, known_drugs)
from typing import List, Dict, Optional, Any
from utils.drug_knowledge_base import get_display_name


_DOSAGE_PATTERN = re.compile(
    r"(?P<name>[A-Za-z][A-Za-z0-9\- ]+)\s*"  # Drug name
    r"(?P<strength>\d{1,5})\s*(?:mg|mcg|g)\s*"  # Strength with units
    r"(?P<freq>(OD|BD|TID|QID|QD|BID|once daily|twice daily|three times daily|four times daily|q\d{1,2}h|every \d{1,2} hours?)?)\s*"  # Frequency
    r"(?:for\s+(?P<duration>\d+)\s*(?:days?|weeks?|months?))?\s*"  # Duration
    r"(?:take\s+)?(?:(?P<dose>\d+)\s+(?:tablet|capsule|pill))?\s*"  # Dosage form
    r"(?:(?:before|after|with)\s+(?:food|meals?))?",  # Timing relative to food
    re.IGNORECASE
)