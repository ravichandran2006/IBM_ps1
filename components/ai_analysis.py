import streamlit as st
from datetime import datetime
from typing import Dict, List, Any
from components.data_extraction import extraction_engine
from components.data_storage import data_storage_manager
from components.user_profile import profile_manager

def show_ai_analysis_interface():
    """Display comprehensive AI analysis interface"""
    if 'user_id' not in st.session_state:
        st.error("Please log in to access AI analysis")
        return

    user_id = st.session_state.user_id

    st.header("🧠 AI Medical Analysis")
    st.write("Upload your medical reports and get instant AI-powered analysis and personalized recommendations!")

    # Check for pending reports
    if 'pending_reports' in st.session_state and st.session_state.pending_reports:
        st.subheader("⏳ Pending Analysis")
        st.info(f"You have {len(st.session_state.pending_reports)} files ready for AI analysis.")

        if st.button("🚀 Start AI Analysis Now", type="primary"):
            process_pending_reports(user_id)
            return

    # Check for start_ai_processing flag
    if st.session_state.get('start_ai_processing', False):
        st.session_state.start_ai_processing = False
        if 'pending_reports' in st.session_state and st.session_state.pending_reports:
            process_pending_reports(user_id)
            return

    # Check for recommendation generation request
    if st.session_state.get('generate_recommendations', False):
        st.session_state.generate_recommendations = False
        generate_recommendations_interface(user_id)
        return

    # Show existing reports and analysis
    show_existing_reports(user_id)

    # Show analysis history
    show_analysis_history(user_id)

def process_pending_reports(user_id: str):
    """Process all pending reports with AI analysis"""
    if 'pending_reports' not in st.session_state or not st.session_state.pending_reports:
        st.warning("No pending reports found!")
        return

    st.subheader("🧠 AI Analysis in Progress")

    pending_reports = st.session_state.pending_reports.copy()
    successful_analyses = []
    failed_analyses = []

    # Create containers for progress tracking
    overall_progress = st.progress(0)
    status_container = st.container()
    results_container = st.container()

    try:
        for i, report_id in enumerate(pending_reports):
            with status_container:
                st.subheader(f"📄 Processing Report {i+1} of {len(pending_reports)}")

                # Process the report
                result = extraction_engine.process_single_report(report_id, user_id)

                if result["success"]:
                    successful_analyses.append(result)
                    st.success(f"✅ Report {i+1} analyzed successfully!")
                else:
                    failed_analyses.append({
                        "report_id": report_id,
                        "error": result.get("error", "Unknown error")
                    })
                    st.error(f"❌ Report {i+1} analysis failed: {result.get('error', 'Unknown error')}")

                # Update overall progress
                overall_progress.progress((i + 1) / len(pending_reports))

        # Clear pending reports
        st.session_state.pending_reports = []

        # Display final results
        with results_container:
            st.subheader("📊 Analysis Complete!")

            col1, col2 = st.columns(2)
            with col1:
                st.metric("Successfully Analyzed", len(successful_analyses))
            with col2:
                st.metric("Failed Analyses", len(failed_analyses))

            if successful_analyses:
                st.success("🎉 Your medical reports have been analyzed! You can now:")
                st.write("• View detailed lab results and health scores")
                st.write("• See critical findings and recommendations")
                st.write("• Generate comprehensive health recommendations")

                if st.button("💡 Generate Comprehensive Recommendations"):
                    generate_recommendations_interface(user_id)

            if failed_analyses:
                st.subheader("❌ Failed Analyses")
                for failed in failed_analyses:
                    st.error(f"Report {failed['report_id']}: {failed['error']}")

    except Exception as e:
        st.error(f"Analysis process failed: {str(e)}")
        print(f"DEBUG: Analysis process error: {str(e)}")

def generate_recommendations_interface(user_id: str):
    """Interface for generating comprehensive recommendations"""
    st.subheader("🧠 Generating Personalized Health Recommendations")

    # Check if user has any processed reports
    reports = data_storage_manager.get_user_reports(user_id)
    processed_reports = [r for r in reports if r['status'] == 'processed']

    if not processed_reports:
        st.warning("⚠️ No processed reports found. Please upload and analyze medical reports first.")
        return

    st.info(f"📊 Analyzing data from {len(processed_reports)} processed reports...")

    # Generate recommendations
    result = extraction_engine.generate_comprehensive_recommendations(user_id)

    if result["success"]:
        st.success("✅ Personalized recommendations generated successfully!")

        # Show summary statistics
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Reports Analyzed", result.get("based_on_reports", 0))
        with col2:
            st.metric("Health Timeline Days", result.get("health_timeline_days", 0))
        with col3:
            st.metric("Trends Analyzed", result.get("trends_analyzed", 0))

        # Redirect to recommendations page
        st.info("💡 Your recommendations are now available in the Recommendations section!")
        if st.button("📋 View Recommendations"):
            st.session_state.current_page = "recommendations"
            st.rerun()
    else:
        st.error(f"❌ Failed to generate recommendations: {result.get('error', 'Unknown error')}")

def show_existing_reports(user_id: str):
    """Show existing uploaded reports and their analysis status"""
    reports = data_storage_manager.get_user_reports(user_id, limit=50)

    if not reports:
        st.info("📁 No reports uploaded yet. Go to the Upload section to add your medical reports!")
        return

    st.subheader("📁 Your Medical Reports")

    # Group reports by status
    pending_reports = [r for r in reports if r['status'] == 'pending']
    processing_reports = [r for r in reports if r['status'] == 'processing']
    processed_reports = [r for r in reports if r['status'] == 'processed']
    failed_reports = [r for r in reports if r['status'] == 'failed']

    # Status summary
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("📄 Total Reports", len(reports))
    with col2:
        st.metric("✅ Processed", len(processed_reports))
    with col3:
        st.metric("⏳ Pending", len(pending_reports))
    with col4:
        st.metric("❌ Failed", len(failed_reports))

    # Show processed reports with health scores
    if processed_reports:
        st.subheader("✅ Analyzed Reports")
        for report in processed_reports[:10]:  # Show last 10
            with st.expander(f"📄 {report['filename']} - {report['upload_date']}"):
                col1, col2 = st.columns(2)
                with col1:
                    st.write(f"**Status:** {report['status'].title()}")
                    st.write(f"**File Type:** {report['file_type'].upper()}")
                with col2:
                    if report['health_score']:
                        st.metric("Health Score", f"{report['health_score']}/100")
                    if report['has_critical_findings']:
                        st.error("⚠️ Contains critical findings")

    # Show pending reports
    if pending_reports:
        st.subheader("⏳ Reports Awaiting Analysis")
        pending_ids = [r['id'] for r in pending_reports]

        for report in pending_reports:
            st.write(f"📄 {report['filename']} - {report['upload_date']}")

        if st.button("🧠 Analyze All Pending Reports", type="primary"):
            st.session_state.pending_reports = pending_ids
            st.rerun()

    # Show failed reports
    if failed_reports:
        st.subheader("❌ Failed Analyses")
        for report in failed_reports:
            with st.expander(f"❌ {report['filename']} - Failed"):
                st.error("Analysis failed - please try re-uploading or contact support")
                if st.button(f"🔄 Retry Analysis", key=f"retry_{report['id']}"):
                    st.session_state.pending_reports = [report['id']]
                    st.rerun()

def show_analysis_history(user_id: str):
    """Show analysis history and health trends"""
    st.subheader("📈 Health Analysis History")

    # Get comprehensive health data
    health_data = data_storage_manager.get_comprehensive_health_data(user_id)

    if not health_data['latest_findings']:
        st.info("📊 No analysis history available. Upload medical reports to see trends!")
        return

    # Health scores over time
    if health_data['health_scores']:
        st.subheader("🎯 Health Score Trend")

        # Create a simple line chart data
        chart_data = {}
        for score_entry in health_data['health_scores']:
            chart_data[score_entry['date']] = score_entry['score']

        if len(chart_data) > 1:
            st.line_chart(chart_data)
        else:
            st.metric("Current Health Score", f"{list(chart_data.values())[0]}/100")

    # Recent findings summary
    if health_data['latest_findings']:
        st.subheader("🔍 Recent Analysis Summary")
        latest = health_data['latest_findings'][0]

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Lab Results", len(latest.get('lab_results', [])))
        with col2:
            st.metric("Critical Findings", len(latest.get('critical_findings', [])))
        with col3:
            if latest.get('health_score'):
                st.metric("Latest Health Score", f"{latest['health_score']}/100")

        # Show critical findings if any
        critical_findings = latest.get('critical_findings', [])
        if critical_findings:
            st.error("🚨 Recent Critical Findings:")
            for finding in critical_findings[:3]:  # Show first 3
                st.write(f"• **{finding.get('test_name', 'Unknown')}**: {finding.get('clinical_concern', 'Requires attention')}")

    # Health trends
    if health_data['trends']:
        st.subheader("📊 Health Parameter Trends")

        improving = []
        concerning = []
        stable = []

        for test_name, trend_data in health_data['trends'].items():
            trend = trend_data['trend']
            change_pct = trend_data.get('change_percent', 0)

            if trend == 'improving':
                improving.append(f"{test_name} ({change_pct:+.1f}%)")
            elif trend == 'concerning':
                concerning.append(f"{test_name} ({change_pct:+.1f}%)")
            else:
                stable.append(test_name)

        col1, col2, col3 = st.columns(3)
        with col1:
            st.success("**📈 Improving Trends**")
            for item in improving[:5]:
                st.write(f"✅ {item}")

        with col2:
            st.warning("**⚠️ Concerning Trends**")
            for item in concerning[:5]:
                st.write(f"⚠️ {item}")

        with col3:
            st.info("**📊 Stable Parameters**")
            for item in stable[:5]:
                st.write(f"📊 {item}")

# Helper function to show AI analysis in the main app
def show_ai_analysis_page():
    """Main AI analysis page"""
    show_ai_analysis_interface()