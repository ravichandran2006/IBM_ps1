import streamlit as st
from datetime import datetime
from typing import Dict, Optional
from sqlalchemy.orm import Session
from sqlalchemy import update  # FIXED: Added missing import
from config.database import db_manager
from database.models import UserProfile

class UserProfileManager:
    def __init__(self):
        self.db = db_manager

    def get_user_profile(self, user_id: str) -> Optional[Dict]:
        """Get user profile data"""
        session = next(self.db.get_db())
        try:
            profile = session.query(UserProfile).filter(UserProfile.user_id == user_id).first()
            if profile:
                return {
                    "id": profile.id,
                    "name": profile.name,
                    "age": profile.age,
                    "gender": profile.gender,
                    "height": profile.height or "",  # FIXED: Handle None
                    "weight": profile.weight or "",  # FIXED: Handle None
                    "blood_group": profile.blood_group or "Unknown",  # FIXED: Handle None
                    "chronic_conditions": profile.chronic_conditions or [],
                    "allergies": profile.allergies or "",  # FIXED: Handle None
                    "family_history": profile.family_history or "",  # FIXED: Handle None
                    "updated_at": profile.updated_at
                }
            return None
        finally:
            session.close()

    def update_user_profile(self, user_id: str, profile_data: Dict) -> bool:
        """Update user profile"""
        session = next(self.db.get_db())
        try:
            # FIXED: Use proper SQLAlchemy 2.0 update syntax
            result = session.execute(
                update(UserProfile)
                .where(UserProfile.user_id == user_id)
                .values(
                    name=profile_data.get('name'),
                    age=profile_data.get('age'),
                    gender=profile_data.get('gender'),
                    height=profile_data.get('height'),
                    weight=profile_data.get('weight'),
                    blood_group=profile_data.get('blood_group'),
                    chronic_conditions=profile_data.get('chronic_conditions'),
                    allergies=profile_data.get('allergies'),
                    family_history=profile_data.get('family_history'),
                    updated_at=datetime.utcnow()
                )
            )

            session.commit()
            return result.rowcount > 0

        except Exception as e:
            session.rollback()
            st.error(f"Profile update failed: {str(e)}")
            return False
        finally:
            session.close()

    def calculate_bmi(self, height: str, weight: str) -> Optional[float]:
        """Calculate BMI from height and weight strings"""
        try:
            # Extract numeric values
            import re

            # Extract weight in kg
            weight_match = re.search(r'(\d+\.?\d*)', str(weight) if weight else "")
            if not weight_match:
                return None
            weight_kg = float(weight_match.group(1))

            # Extract height and convert to meters
            height_str = str(height) if height else ""
            height_match = re.search(r'(\d+)\'?\s*(\d+)', height_str)  # 5'6" format
            if height_match:
                feet = int(height_match.group(1))
                inches = int(height_match.group(2))
                height_m = (feet * 12 + inches) * 0.0254
            else:
                # Try cm format
                height_match = re.search(r'(\d+\.?\d*)', height_str)
                if height_match:
                    height_cm = float(height_match.group(1))
                    height_m = height_cm / 100
                else:
                    return None

            # Calculate BMI
            bmi = weight_kg / (height_m ** 2)
            return round(bmi, 2)

        except Exception:
            return None

def show_profile_interface():
    """Display user profile management interface"""
    if 'user_id' not in st.session_state:
        return

    profile_manager = UserProfileManager()
    current_profile = profile_manager.get_user_profile(st.session_state.user_id)

    st.header("👤 Your Health Profile")

    if current_profile:
        # Calculate BMI if possible
        bmi = None
        if current_profile.get('height') and current_profile.get('weight'):
            bmi = profile_manager.calculate_bmi(current_profile['height'], current_profile['weight'])

        # Show current profile summary
        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Age", f"{current_profile['age']} years")
            st.metric("Gender", current_profile['gender'])

        with col2:
            st.metric("Height", current_profile.get('height') or 'Not set')
            st.metric("Weight", current_profile.get('weight') or 'Not set')

        with col3:
            if bmi:
                bmi_status = "Obese" if bmi >= 30 else "Overweight" if bmi >= 25 else "Normal" if bmi >= 18.5 else "Underweight"
                st.metric("BMI", f"{bmi}", delta=bmi_status)
            else:
                st.metric("BMI", "Not calculated")

            st.metric("Blood Group", current_profile.get('blood_group') or 'Not set')

    # Profile editing form
    with st.expander("✏️ Edit Profile", expanded=not bool(current_profile)):
        with st.form("profile_form"):
            col1, col2 = st.columns(2)

            with col1:
                name = st.text_input("Full Name*", value=current_profile.get('name', '') if current_profile else '')
                age = st.number_input("Age*", min_value=1, max_value=120,
                                    value=current_profile.get('age', 30) if current_profile else 30)
                gender = st.selectbox("Gender*", ["Male", "Female", "Other"],
                                    index=["Male", "Female", "Other"].index(current_profile.get('gender', 'Male')) if current_profile else 0)
                height = st.text_input("Height", placeholder="e.g., 5'6\" or 170cm",
                                     value=current_profile.get('height', '') if current_profile else '')

            with col2:
                weight = st.text_input("Weight", placeholder="e.g., 70kg",
                                     value=current_profile.get('weight', '') if current_profile else '')

                # FIXED: Handle None blood group properly
                blood_group_options = ["Unknown", "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
                current_blood_group = current_profile.get('blood_group') if current_profile else 'Unknown'

                # CRITICAL FIX: Ensure current_blood_group is never None and is in the options list
                if current_blood_group is None or current_blood_group not in blood_group_options:
                    current_blood_group = 'Unknown'

                blood_group = st.selectbox("Blood Group", 
                                         blood_group_options,
                                         index=blood_group_options.index(current_blood_group))

                chronic_conditions = st.multiselect("Chronic Conditions",
                                                   ["None", "Diabetes", "Hypertension", "Heart Disease", "Thyroid", "Asthma", "Other"],
                                                   default=current_profile.get('chronic_conditions', []) if current_profile else [])

            allergies = st.text_area("Allergies", placeholder="List any drug allergies, food allergies, etc.",
                                   value=current_profile.get('allergies', '') if current_profile else '')

            family_history = st.text_area("Family History", 
                                        placeholder="Family history of diabetes, heart disease, cancer, etc.",
                                        value=current_profile.get('family_history', '') if current_profile else '')

            submit_button = st.form_submit_button("💾 Save Profile")

            if submit_button and name:
                profile_data = {
                    'name': name,
                    'age': age,
                    'gender': gender,
                    'height': height,
                    'weight': weight,
                    'blood_group': blood_group,
                    'chronic_conditions': chronic_conditions,
                    'allergies': allergies,
                    'family_history': family_history
                }

                if profile_manager.update_user_profile(st.session_state.user_id, profile_data):
                    st.success("✅ Profile updated successfully!")
                    st.rerun()
                else:
                    st.error("Failed to update profile")

# Global profile manager instance
profile_manager = UserProfileManager()