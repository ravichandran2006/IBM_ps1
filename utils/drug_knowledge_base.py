from typing import List, Dict, Optional
import difflib


_DRUGS: List[Dict] = [
    {
        "name": "paracetamol",
        "display": "Paracetamol (Acetaminophen)",
        "class": "analgesic",
        "age_guidance": {
            "child": {
                "max_mg_per_kg_per_day": 60,
                "min_age": 0,
                "max_age": 11,
                "note": "10–15 mg/kg per dose q4–6h. Max 5 doses in 24h."
            },
            "adult": {
                "min_mg_per_day": 1000,
                "max_mg_per_day": 4000,
                "frequency": {"min": 4, "max": 6},
                "note": "Do not exceed 4g/day. Take with food if GI upset occurs."
            },
            "elderly": {
                "min_mg_per_day": 1000,
                "max_mg_per_day": 3000,
                "frequency": {"min": 4, "max": 6},
                "note": "Consider lower max due to decreased liver function. Monitor liver enzymes."
            }
        },
        "contraindications": [
            "Severe liver disease",
            "Alcohol dependency"
        ],
        "side_effects": [
            "Liver damage (rare, with overdose)",
            "Nausea",
            "Skin reactions (rare)"
        ],
        "alternatives": ["ibuprofen", "aspirin"],
        "monitoring": ["Liver function", "Kidney function"],
    },
    {
        "name": "ibuprofen",
        "display": "Ibuprofen",
        "class": "nsaid",
        "age_guidance": {
            "child": {
                "mg_per_kg_per_dose": 10,
                "interval_hours": 6,
                "min_age": 6,
                "max_age": 11,
                "note": "5–10 mg/kg q6–8h. Not recommended under 6 months."
            },
            "adult": {
                "min_mg_per_day": 600,
                "max_mg_per_day": 1200,
                "rx_max_mg_per_day": 3200,
                "frequency": {"min": 3, "max": 4},
                "note": "OTC max 1.2 g/day (RX up to 3.2 g with supervision). Take with food."
            },
            "elderly": {
                "min_mg_per_day": 600,
                "max_mg_per_day": 1200,
                "frequency": {"min": 3, "max": 4},
                "note": "Use lowest effective dose. Higher risk of GI and CV events."
            }
        },
        "contraindications": [
            "Active peptic ulcer",
            "Severe heart failure",
            "Third trimester pregnancy",
            "History of GI bleeding",
            "Severe kidney disease"
        ],
        "side_effects": [
            "Stomach upset/pain",
            "Heartburn",
            "GI bleeding risk",
            "Increased blood pressure",
            "Kidney problems with long-term use"
        ],
        "alternatives": ["paracetamol", "naproxen", "celecoxib"],
        "monitoring": ["Blood pressure", "Kidney function", "GI symptoms"],
    },
	{
		"name": "amoxicillin",
		"display": "Amoxicillin",
		"class": "antibiotic",
		"age_guidance": {
			"child": {"mg_per_kg_per_day": 40, "divided_doses": 3, "note": "20–45 mg/kg/day in divided doses"},
			"adult": {"per_dose_mg": 500, "frequency_per_day": 3, "note": "500 mg TID typical"},
			"elderly": {"per_dose_mg": 500, "frequency_per_day": 2, "note": "Adjust for renal function"},
		},
		"alternatives": ["azithromycin"],
	},
	{
		"name": "azithromycin",
		"display": "Azithromycin",
		"class": "antibiotic",
		"age_guidance": {
			"child": {"mg_per_kg_day1": 10, "mg_per_kg_day2_5": 5, "note": "Day 1:10 mg/kg; Days 2–5:5 mg/kg"},
			"adult": {"per_day_mg": 500, "days": 3, "note": "500 mg daily x 3 days common"},
			"elderly": {"per_day_mg": 500, "days": 3, "note": "Monitor QT prolongation risk"},
		},
		"alternatives": ["amoxicillin"],
	},
	{
		"name": "atorvastatin",
		"display": "Atorvastatin",
		"class": "statin",
		"age_guidance": {
			"adult": {"per_day_mg": 10, "max_mg_per_day": 80, "note": "Typical 10–80 mg once daily."},
			"elderly": {"per_day_mg": 10, "max_mg_per_day": 40, "note": "Start low; monitor liver enzymes."},
		},
		"alternatives": ["rosuvastatin", "simvastatin"],
	},
	{
		"name": "metformin",
		"display": "Metformin",
		"class": "antidiabetic",
		"age_guidance": {
			"adult": {"per_day_mg": 500, "max_mg_per_day": 2000, "note": "500–2000 mg/day divided; with meals."},
			"elderly": {"per_day_mg": 500, "max_mg_per_day": 1500, "note": "Assess renal function; reduce max dose."},
		},
		"alternatives": ["sitagliptin"],
	},
	{
		"name": "lisinopril",
		"display": "Lisinopril",
		"class": "ace_inhibitor",
		"age_guidance": {
			"adult": {"per_day_mg": 10, "max_mg_per_day": 40, "note": "Start 10 mg daily; titrate."},
			"elderly": {"per_day_mg": 5, "max_mg_per_day": 20, "note": "Start lower; monitor BP/renal function."},
		},
		"alternatives": ["losartan"],
	},
]


_INTERACTIONS: List[Dict[str, str]] = [
	{"drug_a": "ibuprofen", "drug_b": "aspirin", "severity": "moderate", "description": "NSAID + Aspirin may reduce antiplatelet effect and increase GI bleeding risk."},
	{"drug_a": "ibuprofen", "drug_b": "warfarin", "severity": "major", "description": "Increased bleeding risk with anticoagulants."},
	{"drug_a": "azithromycin", "drug_b": "warfarin", "severity": "moderate", "description": "May enhance anticoagulant effect; monitor INR."},
	{"drug_a": "azithromycin", "drug_b": "amiodarone", "severity": "major", "description": "Additive QT prolongation risk."},
]


def get_known_drugs() -> List[str]:
	return [d["name"] for d in _DRUGS]


def get_display_name(drug: str) -> str:
	for d in _DRUGS:
		if d["name"].lower() == (drug or "").lower():
			return d.get("display", d["name"]) or d["name"]
	return drug


def check_drug_interactions(drugs: List[str]) -> List[Dict[str, str]]:
	clean = [d.lower() for d in drugs if d]
	flags: List[Dict[str, str]] = []
	for inter in _INTERACTIONS:
		a = inter["drug_a"].lower()
		b = inter["drug_b"].lower()
		if a in clean and b in clean:
			flags.append({
				"drug_a": get_display_name(a),
				"drug_b": get_display_name(b),
				"severity": inter["severity"],
				"description": inter["description"],
			})
	return flags


def get_age_based_dosage_guidance(drug: Optional[str], age: Optional[int], weight_kg: Optional[float] = None) -> Optional[Dict]:
    if not drug or age is None:
        return None

    # Determine age group and get drug info
    group = "adult"
    if age < 12:
        group = "child"
    elif age >= 65:
        group = "elderly"
    
    drug_info = None
    for d in _DRUGS:
        if d["name"].lower() == drug.lower():
            drug_info = d
            break
    
    if not drug_info:
        return None

    guidance = drug_info.get("age_guidance", {}).get(group)
    if not guidance:
        return None

    # Check age-specific restrictions for children
    if group == "child":
        min_age = guidance.get("min_age")
        max_age = guidance.get("max_age")
        if min_age is not None and age < min_age:
            return {
                "recommended": None,
                "warning": f"Not recommended for children under {min_age} years old",
                "note": guidance.get("note")
            }

    # Calculate recommended dosage
    recommended = {}
    
    # For children with weight-based dosing
    if group == "child" and weight_kg:
        if "mg_per_kg_per_dose" in guidance:
            mg_per_kg = guidance["mg_per_kg_per_dose"]
            per_dose = round(mg_per_kg * weight_kg)
            daily_max = per_dose * (24 / guidance.get("interval_hours", 6))
            recommended = {
                "per_dose_mg": per_dose,
                "frequency_hours": guidance.get("interval_hours"),
                "max_mg_per_day": daily_max
            }
        elif "max_mg_per_kg_per_day" in guidance:
            max_daily = guidance["max_mg_per_kg_per_day"] * weight_kg
            recommended = {
                "min_mg": 0,
                "max_mg": max_daily,
                "frequency_per_day": guidance.get("frequency", {"min": 4, "max": 6})
            }
    
    # For adults and elderly
    else:
        recommended = {
            "min_mg": guidance.get("min_mg_per_day", 0),
            "max_mg": guidance.get("max_mg_per_day"),
            "frequency_per_day": guidance.get("frequency"),
            "rx_max_mg": guidance.get("rx_max_mg_per_day")
        }

    result = {
        "recommended": recommended,
        "note": guidance.get("note"),
        "contraindications": drug_info.get("contraindications", []),
        "side_effects": drug_info.get("side_effects", []),
        "monitoring": drug_info.get("monitoring", [])
    }

    return result


def suggest_alternatives(drug: Optional[str]) -> List[str]:
	if not drug:
		return []
	for d in _DRUGS:
		if d["name"].lower() == drug.lower():
			return d.get("alternatives", [])
	return []


# --------- Canonicalization helpers ---------
_ALIASES = {
	"paracetemol": "paracetamol",
	"acetaminophen": "paracetamol",
	"lipitor": "atorvastatin",
	"zocor": "simvastatin",
}


def canonicalize_drug(name: str) -> Optional[str]:
	if not name:
		return None
	name_l = name.lower().strip()
	if name_l in _ALIASES:
		return _ALIASES[name_l]
	known = get_known_drugs()
	# exact
	if name_l in known:
		return name_l
	# substring containment
	for kd in known:
		if kd in name_l or name_l in kd:
			return kd
	# fuzzy
	match = difflib.get_close_matches(name_l, known, n=1, cutoff=0.75)
	if match:
		return match[0]
	return None

from typing import List, Dict, Any, Optional


class DrugKnowledgeBase:
	"""Lightweight in-project drug reference with a few curated examples.

	This is not a substitute for a real database (e.g., RxNorm, DrugBank, openFDA),
	but provides enough structure to demo interactions, age dosing, and alternatives.
	"""

	def __init__(self):
		self._drugs: Dict[str, Dict[str, Any]] = {}
		self._load_seed_data()

	def _load_seed_data(self) -> None:
		# Minimal dataset; extend as needed
		data = [
			{
				"name": "ibuprofen",
				"classes": ["nsaid"],
				"age_dosing_mg_per_kg": {"child": 10.0},  # 10 mg/kg per dose q6-8h
				"max_daily_mg_child": 40.0,  # mg/kg/day
				"adult_dose_mg": "200-400 mg q6-8h PRN",
				"contraindications": ["active peptic ulcer", "severe renal impairment"],
				"interactions": {  # simplistic
					"warfarin": "Increased bleeding risk",
					"aspirin": "May reduce cardioprotective effect of aspirin"
				},
				"alternatives": ["acetaminophen"],
			},
			{
				"name": "acetaminophen",
				"classes": ["analgesic", "antipyretic"],
				"age_dosing_mg_per_kg": {"child": 15.0},  # 10-15 mg/kg q4-6h
				"max_daily_mg_child": 75.0,  # mg/kg/day (do not exceed 4g total)
				"adult_dose_mg": "325-1000 mg q4-6h; max 3000-4000 mg/day",
				"contraindications": ["severe hepatic impairment"],
				"interactions": {
					"warfarin": "May increase INR with chronic use"
				},
				"alternatives": ["ibuprofen"],
			},
			{
				"name": "warfarin",
				"classes": ["anticoagulant"],
				"adult_dose_mg": "Individualized by INR",
				"contraindications": ["pregnancy", "active bleeding"],
				"interactions": {
					"ibuprofen": "Increased bleeding risk",
					"acetaminophen": "May increase INR with chronic use"
				},
				"alternatives": ["apixaban", "rivaroxaban"],
			},
		]

		for d in data:
			self._drugs[d["name"].lower()] = d

	def list_drug_names(self) -> List[str]:
		return list(self._drugs.keys())

	def get(self, name: str) -> Optional[Dict[str, Any]]:
		return self._drugs.get(name.lower())

	def check_interactions(self, drug_names: List[str]) -> List[Dict[str, Any]]:
		interactions: List[Dict[str, Any]] = []
		lower = [n.lower() for n in drug_names]
		for i, a in enumerate(lower):
			info_a = self._drugs.get(a)
			if not info_a:
				continue
			for b in lower[i+1:]:
				info_b = self._drugs.get(b)
				if not info_b:
					continue
				reason = info_a.get("interactions", {}).get(b) or info_b.get("interactions", {}).get(a)
				if reason:
					interactions.append({
						"drug_a": a,
						"drug_b": b,
						"severity": "moderate",  # placeholder
						"reason": reason,
					})
		return interactions

	def recommend_age_dose(self, drug: str, age_years: int, weight_kg: Optional[float]) -> Optional[Dict[str, Any]]:
		info = self.get(drug)
		if not info:
			return None
		if age_years < 12 and weight_kg is not None:
			mg_per_kg = info.get("age_dosing_mg_per_kg", {}).get("child")
			if mg_per_kg:
				per_dose_mg = round(mg_per_kg * weight_kg)
				max_daily_mg_per_kg = info.get("max_daily_mg_child")
				max_daily_mg = round(max_daily_mg_per_kg * weight_kg) if max_daily_mg_per_kg else None
				return {
					"per_dose_mg": per_dose_mg,
					"max_daily_mg": max_daily_mg,
					"notes": "Verify clinical context; this is educational only",
				}
		# adult fallback
		return {"adult_label": info.get("adult_dose_mg")}

	def alternatives(self, drug: str) -> List[str]:
		info = self.get(drug)
		if not info:
			return []
		return info.get("alternatives", [])


drug_kb = DrugKnowledgeBase()


