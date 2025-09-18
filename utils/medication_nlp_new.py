import re
import difflib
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