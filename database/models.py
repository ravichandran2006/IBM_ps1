from sqlalchemy import Column, Integer, String, Text, DateTime, JSON, Float, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from config.database import Base
from datetime import datetime
import uuid

class User(Base):
    __tablename__ = "users"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String(255), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_login = Column(DateTime, nullable=True)
    
    # Relationships
    profile = relationship("UserProfile", back_populates="user", uselist=False)
    reports = relationship("Report", back_populates="user")
    recommendations = relationship("Recommendation", back_populates="user")

class UserProfile(Base):
    __tablename__ = "user_profiles"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    name = Column(String(255), nullable=False)
    age = Column(Integer, nullable=False)
    gender = Column(String(50), nullable=False)
    height = Column(String(50), nullable=True)
    weight = Column(String(50), nullable=True)
    blood_group = Column(String(10), nullable=True)
    chronic_conditions = Column(JSON, nullable=True)
    allergies = Column(Text, nullable=True)
    family_history = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="profile")

class Report(Base):
    __tablename__ = "reports"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    filename = Column(String(500), nullable=False)
    file_type = Column(String(50), nullable=False)
    file_path = Column(String(1000), nullable=False)
    file_size = Column(Integer, nullable=False)
    upload_date = Column(DateTime, default=datetime.utcnow)
    report_date = Column(DateTime, nullable=True)  # Date from the actual report
    lab_name = Column(String(255), nullable=True)
    status = Column(String(50), default="pending")  # pending, processed, failed
    processing_started_at = Column(DateTime, nullable=True)
    processing_completed_at = Column(DateTime, nullable=True)
    
    # Relationships
    user = relationship("User", back_populates="reports")
    extracted_data = relationship("ExtractedData", back_populates="report", uselist=False)

class ExtractedData(Base):
    __tablename__ = "extracted_data"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    report_id = Column(String, ForeignKey("reports.id"), nullable=False)
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    
    # Extracted content
    lab_results = Column(JSON, nullable=True)
    critical_findings = Column(JSON, nullable=True)
    missing_tests = Column(JSON, nullable=True)
    health_score = Column(Integer, nullable=True)
    ai_analysis = Column(Text, nullable=True)
    citations = Column(JSON, nullable=True)
    
    # Processing metadata
    extraction_model = Column(String(100), nullable=True)
    credibility_score = Column(Integer, nullable=True)
    processing_time_seconds = Column(Float, nullable=True)
    extracted_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    report = relationship("Report", back_populates="extracted_data")

class HealthTimeline(Base):
    __tablename__ = "health_timeline"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    report_id = Column(String, ForeignKey("reports.id"), nullable=True)
    
    # Test details
    test_name = Column(String(255), nullable=False)
    test_category = Column(String(100), nullable=True)  # biochemistry, hematology, etc.
    value = Column(String(100), nullable=False)
    numeric_value = Column(Float, nullable=True)  # For trending
    unit = Column(String(50), nullable=True)
    normal_range = Column(String(100), nullable=True)
    status = Column(String(50), nullable=True)  # normal, high, low, critical
    
    # Timeline
    test_date = Column(DateTime, nullable=False)
    trend = Column(String(50), nullable=True)  # improving, declining, stable
    created_at = Column(DateTime, default=datetime.utcnow)

class Recommendation(Base):
    __tablename__ = "recommendations"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    
    # Recommendation content
    recommendation_type = Column(String(100), nullable=False)  # nutrition, lifestyle, monitoring, tests
    priority = Column(String(50), nullable=False)  # high, medium, low
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=False)
    action_items = Column(JSON, nullable=True)
    
    # Context
    based_on_reports = Column(JSON, nullable=True)  # List of report IDs
    health_score_impact = Column(Integer, nullable=True)
    
    # Status
    is_active = Column(Boolean, default=True)
    user_acknowledged = Column(Boolean, default=False)
    generated_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="recommendations")
