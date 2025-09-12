import streamlit as st
import bcrypt
import uuid
from datetime import datetime
from typing import Dict, Optional
from sqlalchemy.orm import Session
from sqlalchemy import update  # ADDED: Missing import
from config.database import db_manager
from database.models import User, UserProfile

class AuthenticationManager:
    def __init__(self):
        self.db = db_manager
    
    def hash_password(self, password: str) -> str:
        """Hash password using bcrypt"""
        return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    def verify_password(self, password: str, hashed: str) -> bool:
        """Verify password against hash"""
        return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
    
    def register_user(self, email: str, password: str, name: str, age: int, gender: str) -> bool:
        """Register new user"""
        session = next(self.db.get_db())
        try:
            # Check if user already exists
            existing_user = session.query(User).filter(User.email == email).first()
            if existing_user:
                st.error("User with this email already exists!")
                return False
            
            # Create new user
            user = User(
                id=str(uuid.uuid4()),
                email=email,
                password_hash=self.hash_password(password),
                created_at=datetime.utcnow()
            )
            session.add(user)
            session.flush()  # Get the user ID
            
            # Create user profile
            profile = UserProfile(
                user_id=user.id,
                name=name,
                age=age,
                gender=gender
            )
            session.add(profile)
            session.commit()
            
            st.success("✅ Account created successfully!")
            return True
            
        except Exception as e:
            session.rollback()
            st.error(f"Registration failed: {str(e)}")
            return False
        finally:
            session.close()
    
    def login_user(self, email: str, password: str) -> Optional[Dict]:
        """Login user and return user data"""
        session = next(self.db.get_db())
        try:
            user = session.query(User).filter(User.email == email).first()
            
            # FIXED: Convert Column to string for verification
            if user and self.verify_password(password, str(user.password_hash)):
                # FIXED: Use proper SQLAlchemy update
                session.execute(
                    update(User)
                    .where(User.id == user.id)
                    .values(last_login=datetime.utcnow())
                )
                session.commit()
                
                # Get profile
                profile = session.query(UserProfile).filter(UserProfile.user_id == user.id).first()
                
                return {
                    "user_id": user.id,
                    "email": user.email,
                    "name": profile.name if profile else "Unknown",
                    "profile": profile
                }
            else:
                return None
                
        except Exception as e:
            session.rollback()
            st.error(f"Login failed: {str(e)}")
            return None
        finally:
            session.close()
    
    def logout_user(self):
        """Logout user and clear session"""
        keys_to_clear = [
            'authenticated', 'user_id', 'user_email', 'user_name', 
            'user_profile', 'uploaded_files', 'analysis_results'
        ]
        for key in keys_to_clear:
            if key in st.session_state:
                del st.session_state[key]

def show_auth_interface():
    """Display authentication interface"""
    auth_manager = AuthenticationManager()
    
    if 'authenticated' not in st.session_state:
        st.session_state.authenticated = False
    
    if not st.session_state.authenticated:
        st.title("🏥 Healthcare AI System")
        
        tab1, tab2 = st.tabs(["🔑 Login", "📝 Register"])
        
        with tab1:
            st.subheader("Login to Your Account")
            
            with st.form("login_form"):
                email = st.text_input("Email Address")
                password = st.text_input("Password", type="password")
                login_button = st.form_submit_button("🔑 Login")
                
                if login_button and email and password:
                    user_data = auth_manager.login_user(email, password)
                    if user_data:
                        st.session_state.authenticated = True
                        st.session_state.user_id = user_data['user_id']
                        st.session_state.user_email = user_data['email']
                        st.session_state.user_name = user_data['name']
                        st.session_state.user_profile = user_data['profile']
                        st.success(f"Welcome back, {user_data['name']}!")
                        st.rerun()
                    else:
                        st.error("Invalid email or password")
        
        with tab2:
            st.subheader("Create New Account")
            
            with st.form("register_form"):
                reg_email = st.text_input("Email Address", key="reg_email")
                reg_password = st.text_input("Password", type="password", key="reg_password")
                reg_password_confirm = st.text_input("Confirm Password", type="password")
                
                col1, col2 = st.columns(2)
                with col1:
                    reg_name = st.text_input("Full Name")
                    reg_age = st.number_input("Age", min_value=1, max_value=120, value=30)
                with col2:
                    reg_gender = st.selectbox("Gender", ["Male", "Female", "Other"])
                
                register_button = st.form_submit_button("📝 Create Account")
                
                if register_button:
                    if not all([reg_email, reg_password, reg_name]):
                        st.error("Please fill in all required fields")
                    elif reg_password != reg_password_confirm:
                        st.error("Passwords do not match")
                    elif len(reg_password) < 6:
                        st.error("Password must be at least 6 characters")
                    else:
                        if auth_manager.register_user(reg_email, reg_password, reg_name, reg_age, reg_gender):
                            st.info("✅ Account created! Please login with your credentials.")
        
        return False  # Not authenticated
    
    else:
        # User is authenticated, show logout option in sidebar
        with st.sidebar:
            st.write(f"👤 **{st.session_state.user_name}**")
            st.write(f"📧 {st.session_state.user_email}")
            
            if st.button("🚪 Logout"):
                auth_manager.logout_user()
                st.rerun()
        
        return True  # Authenticated

# Global auth manager instance
auth_manager = AuthenticationManager()
