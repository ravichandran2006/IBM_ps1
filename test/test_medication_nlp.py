import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.medication_nlp import parse_prescription_text, parse_patient_vitals, parse_patient_age

def test_medication_extraction():
    # Test case 1: Standard prescription format
    test_text = """
    Metformin 500mg BD for 30 days
    Lisinopril 10mg OD
    Aspirin 75mg once daily with food
    """
    
    results = parse_prescription_text(test_text)
    print("\nTest 1 - Standard Prescriptions:")
    for med in results:
        print(f"- {med}")

    # Test case 2: Complex format with vitals
    test_text_2 = """
    Age: 45 years
    BP: 120/80
    Weight: 70 kg
    Height: 170 cm
    Temperature: 37.2 C
    
    Medications:
    1. Amoxicillin 500mg TID for 7 days
    2. Paracetamol 650mg q6h when needed
    3. Vitamin D3 60000IU once weekly for 8 weeks
    """
    
    print("\nTest 2 - Complex Format:")
    medications = parse_prescription_text(test_text_2)
    vitals = parse_patient_vitals(test_text_2)
    age = parse_patient_age(test_text_2)
    
    print(f"Age: {age} years")
    print("Vitals:", vitals)
    print("Medications:")
    for med in medications:
        print(f"- {med}")

if __name__ == "__main__":
    test_medication_extraction()