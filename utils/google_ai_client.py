# utils/google_ai_client.py - FULLY FIXED VERSION

try:
    import google.generativeai as genai
    from google.generativeai.types import GenerationConfig
    genai_available = True
except ImportError:
    print("Warning: Google Generative AI not installed. Run: pip install google-generativeai")
    genai = None
    GenerationConfig = None
    genai_available = False

import streamlit as st
import json
import re
from typing import Dict, List, Any, Optional, Union
from config.settings import settings


class GoogleHealthcareClient:
    def __init__(self):
        self.api_key = settings.GOOGLE_AI_API_KEY
        self.model = None

        if self.api_key and genai_available:
            try:
                genai.configure(api_key=self.api_key)# type: ignore
                self.model = genai.GenerativeModel(settings.GOOGLE_AI_MODEL)# type: ignore
                st.success("✅ Google AI connected successfully!")
            except Exception as e:
                st.error(f"❌ Google AI connection failed: {str(e)}")
                self.model = None
        else:
            if not self.api_key:
                st.error("🔑 Google AI API key not found! Add GOOGLE_AI_API_KEY to your .env file")
            else:
                st.error("❌ Google AI library not installed. Run: pip install google-generativeai")

    def extract_medical_data(self, report_content: str, patient_profile: Dict) -> Dict[str, Any]:
        """Extract medical data using Gemini"""
        if not self.model:
            return self._create_fallback_response()

        medical_prompt = f"""
You are a medical AI assistant analyzing laboratory reports. Extract structured information from this medical report.

PATIENT PROFILE:
- Name: {patient_profile.get('name', 'Unknown')}
- Age: {patient_profile.get('age', 'Unknown')} years
- Gender: {patient_profile.get('gender', 'Unknown')}
- Height: {patient_profile.get('height', 'Unknown')}
- Weight: {patient_profile.get('weight', 'Unknown')}
- BMI: {self._calculate_bmi(patient_profile)}

MEDICAL REPORT:
{report_content}

Provide a detailed JSON analysis with this EXACT structure:

{{
  "lab_results": [
    {{
      "test_name": "standardized name",
      "value": "numeric value",
      "unit": "measurement unit",
      "normal_range": "reference range",
      "status": "Normal/High/Low/Critical",
      "clinical_significance": "medical interpretation",
      "department": "lab department"
    }}
  ],
  "critical_findings": [
    {{
      "test_name": "abnormal test",
      "current_value": "patient value",
      "normal_range": "expected range",
      "severity": "Mild/Moderate/Severe",
      "clinical_concern": "health implications",
      "action_needed": "recommended next steps"
    }}
  ],
  "missing_tests": [
    {{
      "test_name": "recommended missing test",
      "reason": "why this test is important",
      "urgency": "High/Medium/Low"
    }}
  ],
  "health_score_components": {{
    "cardiovascular_risk": 85,
    "metabolic_health": 75,
    "immune_system": 90,
    "kidney_function": 80,
    "overall_health_score": 82
  }},
  "recommendations": [
    "Specific actionable health recommendations based on the findings"
  ],
  "ai_insights": {{
    "key_observations": ["3-5 most important findings"],
    "risk_factors_identified": ["specific risk factors"],
    "positive_health_indicators": ["good aspects"],
    "areas_requiring_attention": ["concerns"]
  }}
}}

Extract ALL numerical lab values. Focus on accuracy and provide evidence-based medical insights.
"""

        try:
            # FIXED: Simplified generation config handling
            generation_config = {
                "temperature": settings.GOOGLE_AI_SETTINGS.get("temperature", 0.1),
                "max_output_tokens": settings.GOOGLE_AI_SETTINGS.get("max_output_tokens", 8192),
                "top_p": settings.GOOGLE_AI_SETTINGS.get("top_p", 0.95),
                "top_k": settings.GOOGLE_AI_SETTINGS.get("top_k", 64)
            }

            response = self.model.generate_content(
                medical_prompt,
                generation_config=generation_config # type: ignore
            )

            return self._parse_gemini_response(response.text)

        except Exception as e:
            st.error(f"Google AI analysis failed: {str(e)}")
            print(f"DEBUG: Google AI error: {str(e)}")
            return self._create_fallback_response()

    def generate_recommendations(self, patient_data: Dict, health_history: Optional[List[Dict]] = None) -> Dict[str, Any]:
        """Generate personalized recommendations using Google AI"""
        if not self.model:
            return self._create_fallback_recommendations()

        # FIXED: Proper handling of optional health_history
        history_text = ""
        if health_history:
            history_text = "\nHEALTH HISTORY:\n"
            for entry in health_history[-5:]:  # Last 5 reports
                history_text += f"- {entry.get('date', 'Unknown date')}: Health Score {entry.get('score', 'N/A')}\n"

        recommendation_prompt = f"""
As a healthcare AI specialist, provide comprehensive personalized recommendations for this patient:

PATIENT DATA: {json.dumps(patient_data, indent=2)}

{history_text}

Provide structured recommendations in JSON format:

{{
  "immediate_actions": [
    "Urgent actions to take within next 1-2 weeks"
  ],
  "short_term_goals": [
    "Health targets for 1-3 months with specific metrics"
  ],
  "long_term_strategy": [
    "6-12 month health planning and prevention strategies"
  ],
  "nutrition": [
    "Specific dietary recommendations based on lab results"
  ],
  "exercise": [
    "Physical activity suggestions tailored to health status"
  ],
  "monitoring": [
    "Follow-up tests and health tracking schedule"
  ]
}}

Base all recommendations on current medical evidence and focus on actionable, specific advice.
Consider the patient's age, gender, current health status, and any critical findings.
"""

        try:
            # FIXED: Simplified generation config
            generation_config = {
                "temperature": 0.2,
                "max_output_tokens": 4096,
                "top_p": 0.9,
                "top_k": 40
            }

            response = self.model.generate_content(
                recommendation_prompt,
                generation_config=generation_config # type: ignore
            )

            return self._parse_recommendations(response.text)

        except Exception as e:
            st.error(f"Recommendation generation failed: {str(e)}")
            print(f"DEBUG: Recommendation generation error: {str(e)}")
            return self._create_fallback_recommendations()

    def research_condition(self, condition: str, patient_context: str = "") -> Dict[str, Any]:
        """Research specific medical condition"""
        if not self.model:
            return {"error": "Google AI not available"}

        research_prompt = f"""
Research the medical condition: {condition}

Patient Context: {patient_context}

Provide comprehensive information including:
1. Current diagnostic criteria and guidelines
2. Treatment recommendations
3. Risk factors and prevention strategies
4. Patient education points
5. Prognosis and management

Focus on evidence-based, current medical information.
"""

        try:
            response = self.model.generate_content(research_prompt)
            return {
                'research_content': response.text,
                'condition': condition,
                '_metadata': {
                    'api_source': 'google_ai',
                    'credibility_score': 85
                }
            }
        except Exception as e:
            return {"error": f"Research failed: {str(e)}"}

    def _calculate_bmi(self, patient_profile: Dict) -> str:
        """Calculate BMI from patient profile"""
        try:
            height = patient_profile.get('height', '')
            weight = patient_profile.get('weight', '')

            if not height or not weight:
                return "Unknown"

            # Extract numeric values
            import re

            # Extract weight in kg
            weight_match = re.search(r'(\d+\.?\d*)', str(weight))
            if not weight_match:
                return "Unknown"
            weight_kg = float(weight_match.group(1))

            # Extract height and convert to meters
            height_match = re.search(r'(\d+)\'?\s*(\d+)', str(height))  # 5'6" format
            if height_match:
                feet = int(height_match.group(1))
                inches = int(height_match.group(2))
                height_m = (feet * 12 + inches) * 0.0254
            else:
                # Try cm format
                height_match = re.search(r'(\d+\.?\d*)', str(height))
                if height_match:
                    height_cm = float(height_match.group(1))
                    height_m = height_cm / 100
                else:
                    return "Unknown"

            # Calculate BMI
            bmi = weight_kg / (height_m ** 2)
            return f"{bmi:.1f}"

        except Exception:
            return "Unknown"

    def _parse_gemini_response(self, response_text: str) -> Dict[str, Any]:
        """Parse Gemini response and extract JSON"""
        try:
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group())
                parsed['_metadata'] = {
                    'api_source': 'google_ai',
                    'model': settings.GOOGLE_AI_MODEL,
                    'credibility_score': 90,
                    'processing_time': 'real-time'
                }
                return parsed
        except json.JSONDecodeError as e:
            st.warning(f"JSON parsing failed: {str(e)}")
        except Exception as e:
            st.warning(f"Response parsing error: {str(e)}")

        # Fallback parsing - extract key information from text
        fallback_data = self._extract_fallback_data(response_text)
        fallback_data['_metadata'] = {
            'api_source': 'google_ai',
            'model': settings.GOOGLE_AI_MODEL,
            'parsing_status': 'partial',
            'credibility_score': 75
        }
        return fallback_data

    def _parse_recommendations(self, response_text: str) -> Dict[str, Any]:
        """Parse recommendation response"""
        try:
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group())
                parsed['_metadata'] = {
                    'api_source': 'google_ai',
                    'credibility_score': 85
                }
                return parsed
        except Exception:
            pass

        # Fallback recommendation parsing
        return {
            'immediate_actions': ['Consult with your healthcare provider about recent test results'],
            'short_term_goals': ['Schedule follow-up appointments as recommended'],
            'long_term_strategy': ['Maintain regular health checkups'],
            'nutrition': ['Follow a balanced diet as advised by your doctor'],
            'exercise': ['Engage in regular physical activity appropriate for your condition'],
            'monitoring': ['Track your health metrics regularly'],
            'raw_content': response_text,
            '_metadata': {
                'api_source': 'google_ai',
                'parsing_status': 'fallback',
                'credibility_score': 60
            }
        }

    def _extract_fallback_data(self, response_text: str) -> Dict[str, Any]:
        """Extract data from text when JSON parsing fails"""
        # Simple text-based extraction
        lab_results = []
        critical_findings = []

        # Look for common patterns in medical reports
        lines = response_text.split('\n')
        for line in lines:
            # Look for test results patterns
            if any(keyword in line.lower() for keyword in ['hemoglobin', 'cholesterol', 'glucose', 'creatinine']):
                # Extract numerical values
                import re
                numbers = re.findall(r'\d+\.?\d*', line)
                if numbers:
                    lab_results.append({
                        'test_name': line.split(':')[0].strip() if ':' in line else 'Unknown Test',
                        'value': numbers[0],
                        'unit': 'Unknown',
                        'status': 'Unknown'
                    })

        return {
            'raw_analysis': response_text,
            'lab_results': lab_results,
            'critical_findings': critical_findings,
            'health_score_components': {'overall_health_score': 70},
            'recommendations': ['Please review the detailed analysis above'],
            'ai_insights': {
                'key_observations': ['Analysis available in raw text'],
                'risk_factors_identified': [],
                'positive_health_indicators': [],
                'areas_requiring_attention': []
            }
        }

    def _create_fallback_response(self) -> Dict[str, Any]:
        """Fallback response when API fails"""
        return {
            'lab_results': [],
            'critical_findings': [],
            'missing_tests': [],
            'health_score_components': {'overall_health_score': 50},
            'recommendations': ['Please configure Google AI API key for personalized analysis'],
            'ai_insights': {
                'key_observations': ['API not configured'],
                'risk_factors_identified': [],
                'positive_health_indicators': [],
                'areas_requiring_attention': ['Configure Google AI API']
            },
            '_metadata': {
                'api_source': 'fallback',
                'credibility_score': 0,
                'error': 'Google AI API not configured'
            }
        }

    def _create_fallback_recommendations(self) -> Dict[str, Any]:
        """Fallback recommendations when API fails"""
        return {
            'immediate_actions': ['Configure Google AI API key to get personalized recommendations'],
            'short_term_goals': ['Set up proper AI analysis for your health data'],
            'long_term_strategy': ['Use AI-powered insights for better health management'],
            'nutrition': ['Consult with healthcare provider for dietary advice'],
            'exercise': ['Follow general exercise guidelines appropriate for your age'],
            'monitoring': ['Regular health checkups with your doctor'],
            '_metadata': {
                'api_source': 'fallback',
                'credibility_score': 0,
                'error': 'Google AI API not configured'
            }
        }


# Global client instance
google_ai_client = GoogleHealthcareClient()