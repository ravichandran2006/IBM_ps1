import streamlit as st

# Page configuration must be the first Streamlit command
st.set_page_config(
    page_title="🏥 Healthcare AI System",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

import pandas as pd
from datetime import datetime
import os
from pathlib import Path
from typing import Optional

# Import all components
from config.settings import settings
from database.migrations import setup_database
from components.auth import show_auth_interface  # This should now work
from components.user_profile import show_profile_interface
from components.file_upload import show_upload_interface
from components.data_extraction import extraction_engine
from components.recommendations import recommendation_manager
from components.prescription_upload import show_prescription_upload_interface
from utils.helpers import format_file_size, get_app_version

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    
    .success-box {
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        border-radius: 0.375rem;
        padding: 1rem;
        margin: 1rem 0;
    }
    
    .warning-box {
        background-color: #fff3cd;
        border: 1px solid #ffeaa7;
        border-radius: 0.375rem;
        padding: 1rem;
        margin: 1rem 0;
    }
    
    .error-box {
        background-color: #f8d7da;
        border: 1px solid #f5c6cb;
        border-radius: 0.375rem;
        padding: 1rem;
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)

def initialize_app():
    """Initialize the application"""
    
    # Setup database
    if not setup_database():
        st.error("❌ Failed to initialize database. Please check your configuration.")
        st.stop()
    
    # Initialize session state
    if 'app_initialized' not in st.session_state:
        st.session_state.app_initialized = True
        st.session_state.current_page = "dashboard"
    
    # FIXED: Check Google AI API key instead of Perplexity
    if not settings.GOOGLE_AI_API_KEY:
        st.sidebar.error("🔑 Google AI API key missing! Add it to your .env file.")

def show_sidebar_navigation():
    """Show sidebar navigation for authenticated users"""
    
    if 'authenticated' in st.session_state and st.session_state.authenticated:
        st.sidebar.title("🏥 Healthcare AI")
        
        # User info
        st.sidebar.write(f"👤 **{st.session_state.get('user_name', 'User')}**")
        st.sidebar.divider()
        
        # Navigation menu
        pages = {
            "🏠 Dashboard": "dashboard",
            "📤 Upload Reports": "upload",
            "🧠 AI Analysis": "analysis", 
            "💡 Recommendations": "recommendations",
            "👤 Profile": "profile",
            "📊 Health Timeline": "timeline",
            "💊 Upload Prescription": "prescription"
        }
        
        selected_page = st.sidebar.radio("Navigation", list(pages.keys()))
        st.session_state.current_page = pages[selected_page]
        
        # Quick stats
        user_id = st.session_state.get('user_id')
        if user_id:
            show_sidebar_stats(user_id)
        
        # App info
        st.sidebar.divider()
        st.sidebar.caption(f"Version: {get_app_version()}")
        st.sidebar.caption("Powered by Google AI")  # FIXED: Changed from Perplexity

def show_sidebar_stats(user_id: str):
    """Show quick statistics in sidebar"""
    try:
        from components.data_storage import data_storage_manager
        
        # Get recent reports count
        reports = data_storage_manager.get_user_reports(user_id, limit=100)
        total_reports = len(reports)
        processed_reports = len([r for r in reports if r['status'] == 'processed'])
        
        # Get recent recommendations count
        recommendations = data_storage_manager.get_user_recommendations(user_id)
        pending_recommendations = len([r for r in recommendations if not r['acknowledged']])
        
        st.sidebar.subheader("📊 Quick Stats")
        st.sidebar.metric("Reports Uploaded", total_reports)
        st.sidebar.metric("Reports Processed", processed_reports)
        st.sidebar.metric("Pending Actions", pending_recommendations)
        
    except Exception as e:
        st.sidebar.error(f"Stats error: {str(e)}")

def show_dashboard():
    """Show main dashboard"""
    st.markdown('<h1 class="main-header">🏥 Healthcare AI Dashboard</h1>', unsafe_allow_html=True)
    
    user_id = st.session_state.get('user_id')
    if not user_id:
        st.error("User ID not found in session")
        return
    
    # Welcome message
    st.write(f"Welcome back, **{st.session_state.get('user_name', 'User')}**! 👋")
    
    # Quick action buttons
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        if st.button("📤 Upload New Report", use_container_width=True):
            st.session_state.current_page = "upload"
            st.rerun()
    
    with col2:
        if st.button("🧠 Start AI Analysis", use_container_width=True):
            st.session_state.current_page = "analysis"
            st.rerun()
    
    with col3:
        if st.button("💡 View Recommendations", use_container_width=True):
            st.session_state.current_page = "recommendations"
            st.rerun()
    
    with col4:
        if st.button("👤 Update Profile", use_container_width=True):
            st.session_state.current_page = "profile"
            st.rerun()
    
    st.divider()
    
    # Recent activity and insights
    col1, col2 = st.columns(2)
    
    with col1:
        show_recent_activity(user_id)
    
    with col2:
        show_health_summary(user_id)

def show_recent_activity(user_id: str):
    """Show recent activity summary"""
    st.subheader("📋 Recent Activity")
    
    try:
        from components.data_storage import data_storage_manager
        
        # Get recent reports
        recent_reports = data_storage_manager.get_user_reports(user_id, limit=5)
        
        if recent_reports:
            for report in recent_reports:
                status_emoji = {
                    'processed': '✅',
                    'processing': '⏳',
                    'pending': '📋',
                    'failed': '❌'
                }.get(report['status'], '❓')
                
                col_a, col_b = st.columns([3, 1])
                with col_a:
                    st.write(f"{status_emoji} **{report['filename']}**")
                    st.caption(f"Uploaded: {report['upload_date']}")
                with col_b:
                    if report['health_score']:
                        st.metric("Score", f"{report['health_score']}/100")
        else:
            st.info("No reports uploaded yet. Upload your first medical report to get started!")
            
    except Exception as e:
        st.error(f"Failed to load recent activity: {str(e)}")

def show_health_summary(user_id: str):
    """Show health summary"""
    st.subheader("🎯 Health Summary")
    
    try:
        from components.data_storage import data_storage_manager
        
        # Get comprehensive health data
        health_data = data_storage_manager.get_comprehensive_health_data(user_id)
        
        if health_data['health_scores']:
            # Current health score
            current_score = health_data['health_scores'][-1]['score']
            
            # Score trend
            if len(health_data['health_scores']) >= 2:
                previous_score = health_data['health_scores'][-2]['score']
                trend = current_score - previous_score
                
                st.metric(
                    "Current Health Score",
                    f"{current_score}/100",
                    delta=f"{trend:+.1f}",
                    delta_color="normal"
                )
            else:
                st.metric("Current Health Score", f"{current_score}/100")
            
            # Critical findings count
            latest_findings = health_data.get('latest_findings', [])
            if latest_findings:
                critical_count = len(latest_findings[0].get('critical_findings', []))
                if critical_count > 0:
                    st.warning(f"⚠️ {critical_count} critical findings require attention")
                else:
                    st.success("✅ No critical findings in latest report")
        else:
            st.info("Upload your medical reports to see your health summary!")
            
    except Exception as e:
        st.error(f"Failed to load health summary: {str(e)}")

def show_analysis_page():
    """Show AI analysis page"""
    st.header("🧠 AI Analysis Center")
    
    user_id = st.session_state.get('user_id')
    if not user_id:
        st.error("User ID not found in session")
        return
    
    # Check for pending reports
    pending_reports = st.session_state.get('pending_reports', [])
    
    if pending_reports:
        st.success(f"📋 You have {len(pending_reports)} reports ready for AI analysis!")
        
        analysis_mode = st.radio(
            "Analysis Mode:",
            ["🔍 Analyze Individual Reports", "📊 Batch Analysis", "💡 Generate Comprehensive Recommendations"],
            horizontal=True
        )
        
        if analysis_mode == "🔍 Analyze Individual Reports":
            st.subheader("Single Report Analysis")
            
            selected_report = st.selectbox("Select report to analyze:", pending_reports)
            
            if st.button("🚀 Start Analysis") and selected_report:
                result = extraction_engine.process_single_report(selected_report, user_id)
                
                if result["success"]:
                    st.success("✅ Analysis completed successfully!")
                    
                    # Show results summary
                    col1, col2, col3 = st.columns(3)
                    
                    with col1:
                        st.metric("Health Score", f"{result.get('health_score', 0)}/100")
                    with col2:
                        st.metric("Lab Tests", result.get('lab_results_count', 0))
                    with col3:
                        st.metric("Critical Findings", result.get('critical_findings_count', 0))
                    
                    # Remove from pending
                    if 'pending_reports' in st.session_state and selected_report in st.session_state.pending_reports:
                        st.session_state.pending_reports.remove(selected_report)
                else:
                    st.error(f"Analysis failed: {result.get('error', 'Unknown error')}")
        
        elif analysis_mode == "📊 Batch Analysis":
            st.subheader("Batch Report Analysis")
            
            st.info(f"This will analyze all {len(pending_reports)} pending reports.")
            
            if st.button("🚀 Start Batch Analysis"):
                results = extraction_engine.process_bulk_reports(pending_reports, user_id)
                
                # Show results
                col1, col2 = st.columns(2)
                
                with col1:
                    st.success(f"✅ Successfully processed: {len(results['successful_reports'])}")
                
                with col2:
                    if results['failed_reports']:
                        st.error(f"❌ Failed to process: {len(results['failed_reports'])}")
                
                # Clear pending reports
                st.session_state.pending_reports = []
        
        elif analysis_mode == "💡 Generate Comprehensive Recommendations":
            st.subheader("Comprehensive Health Recommendations")
            
            st.info("Generate personalized recommendations based on all your health data.")
            
            if st.button("🧠 Generate Recommendations"):
                result = extraction_engine.generate_comprehensive_recommendations(user_id)
                
                if result["success"]:
                    st.success("✅ Recommendations generated successfully!")
                    st.info("View your recommendations in the 💡 Recommendations tab.")
                else:
                    st.error(f"Recommendation generation failed: {result.get('error', 'Unknown error')}")
    
    else:
        st.info("No reports pending analysis. Upload some medical reports first!")
        
        if st.button("📤 Go to Upload Page"):
            st.session_state.current_page = "upload"
            st.rerun()

def show_timeline_page():
    """Show health timeline page"""
    st.header("📊 Your Health Timeline")
    
    user_id = st.session_state.get('user_id')
    if not user_id:
        st.error("User ID not found in session")
        return
    
    try:
        from components.data_storage import data_storage_manager
        
        # Get health timeline data
        timeline_data = data_storage_manager.get_health_timeline(user_id, days=365)
        
        if timeline_data:
            # Convert to DataFrame for better visualization
            df = pd.DataFrame(timeline_data)
            df['test_date'] = pd.to_datetime(df['test_date'])
            
            # Test selector
            available_tests = df['test_name'].unique()
            selected_tests = st.multiselect("Select tests to display:", available_tests)
            
            if selected_tests:
                # Filter data
                filtered_df = df[df['test_name'].isin(selected_tests)]
                
                # Create pivot table for plotting
                pivot_df = filtered_df.pivot(index='test_date', columns='test_name', values='numeric_value')
                
                # Plot timeline
                st.line_chart(pivot_df)
                
                # Show data table
                with st.expander("📋 Raw Data"):
                    st.dataframe(filtered_df[['test_date', 'test_name', 'value', 'status']])
            else:
                st.info("Select tests to display the timeline.")
        else:
            st.info("No timeline data available. Upload and analyze medical reports to build your health timeline!")
            
    except Exception as e:
        st.error(f"Failed to load timeline data: {str(e)}")

def main():
    """Main application function"""
    
    # Initialize app
    initialize_app()
    
    # Show authentication interface
    authenticated = show_auth_interface()
    
    if authenticated:
        # Show sidebar navigation
        show_sidebar_navigation()
        
        # Show selected page
        current_page = st.session_state.get('current_page', 'dashboard')
        user_id = st.session_state.get('user_id')
        
        if current_page == "dashboard":
            show_dashboard()
        elif current_page == "upload":
            show_upload_interface()
        elif current_page == "analysis":
            show_analysis_page()
        elif current_page == "recommendations":
            if user_id:
                recommendation_manager.show_recommendations_interface(user_id)
                st.divider()
                recommendation_manager.show_health_insights_dashboard(user_id)
        elif current_page == "profile":
            show_profile_interface()
        elif current_page == "timeline":
            show_timeline_page()
        elif current_page == "prescription":
            if user_id:
                show_prescription_upload_interface(user_id)
            else:
                st.error("User ID not found in session")
        else:
            st.error(f"Unknown page: {current_page}")

if __name__ == "__main__":
    main()
