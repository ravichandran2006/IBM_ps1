import streamlit as st
import asyncio
from datetime import datetime, timezone
from datetime import datetime
from typing import Dict, List, Any, Optional
from concurrent.futures import ThreadPoolExecutor
from utils.file_processors import file_processor
from utils.google_ai_client import google_ai_client
from components.data_storage import data_storage_manager
from components.user_profile import profile_manager
from config.database import db_manager
from database.models import Report
from sqlalchemy import update

class DataExtractionEngine:
    def __init__(self):
        self.file_processor = file_processor
        self.ai_client = google_ai_client
        self.storage_manager = data_storage_manager
        self.profile_manager = profile_manager

    def process_single_report(self, report_id: str, user_id: str) -> Dict[str, Any]:
        """Process a single report through the complete AI extraction pipeline"""
        print(f"DEBUG: Starting processing for report {report_id}, user {user_id}")  # DEBUG

        # Update report status
        self._update_report_status(report_id, "processing")

        try:
            # Step 1: Get report file info
            st.write("📄 **Step 1:** Extracting content from file...")
            report_info = self._get_report_info(report_id)
            if not report_info:
                return {"success": False, "error": "Report not found"}

            print(f"DEBUG: Found report info: {report_info['filename']}")  # DEBUG

            # Step 2: Process file to extract content
            st.write("🔍 **Step 2:** Processing file content...")
            file_content = self.file_processor.process_file(report_info['file_path'])

            if not file_content['success']:
                self._update_report_status(report_id, "failed")
                return {"success": False, "error": f"File processing failed: {file_content['error']}"}

            print(f"DEBUG: File content extracted successfully, length: {len(file_content.get('content', ''))}")  # DEBUG

            # Step 3: Get user profile for personalization
            st.write("👤 **Step 3:** Loading your health profile...")
            user_profile = self.profile_manager.get_user_profile(user_id)
            if not user_profile:
                user_profile = {"name": "User", "age": 30, "gender": "Unknown", "height": "", "weight": ""}

            print(f"DEBUG: User profile loaded: {user_profile.get('name', 'Unknown')}")  # DEBUG

            # Step 4: AI extraction using Google AI
            st.write("🧠 **Step 4:** Google AI is analyzing your medical data...")

            with st.spinner("Google AI is processing your report..."):
                extracted_data = self.ai_client.extract_medical_data(
                    report_content=file_content['content'],
                    patient_profile=user_profile
                )

            if 'error' in extracted_data:
                self._update_report_status(report_id, "failed")
                return {"success": False, "error": f"AI extraction failed: {extracted_data['error']}"}

            print(f"DEBUG: AI extraction completed. Lab results: {len(extracted_data.get('lab_results', []))}")  # DEBUG

            # Step 5: Save extracted data
            st.write("💾 **Step 5:** Saving analysis results...")
            save_success = self.storage_manager.save_extracted_data(
                report_id=report_id,
                user_id=user_id,
                extracted_data=extracted_data
            )

            if not save_success:
                return {"success": False, "error": "Failed to save extracted data"}

            # Step 6: Update report status to completed
            self._update_report_status(report_id, "processed")

            # Step 7: Return success with summary
            st.write("✅ **Complete!** Your report has been analyzed successfully.")

            summary = self._create_extraction_summary(extracted_data)

            # Display results immediately
            self._display_analysis_results(extracted_data, summary)

            return {
                "success": True,
                "report_id": report_id,
                "extraction_summary": summary,
                "health_score": extracted_data.get('health_score_components', {}).get('overall_health_score'),
                "critical_findings_count": len(extracted_data.get('critical_findings', [])),
                "lab_results_count": len(extracted_data.get('lab_results', [])),
                "credibility_score": extracted_data.get('_metadata', {}).get('credibility_score', 0)
            }

        except Exception as e:
            self._update_report_status(report_id, "failed")
            st.error(f"Processing failed: {str(e)}")
            print(f"DEBUG: Processing error: {str(e)}")  # DEBUG
            return {"success": False, "error": str(e)}

    def _display_analysis_results(self, extracted_data: Dict, summary: Dict):
        """Display the analysis results to the user"""
        st.subheader("📊 Analysis Results")

        # Health Score
        health_score = extracted_data.get('health_score_components', {}).get('overall_health_score', 0)
        if health_score:
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Overall Health Score", f"{health_score}/100")
            with col2:
                st.metric("Lab Tests Analyzed", summary.get('total_lab_tests', 0))
            with col3:
                st.metric("Critical Findings", summary.get('critical_findings', 0))

        # Lab Results
        lab_results = extracted_data.get('lab_results', [])
        if lab_results:
            st.subheader("🧪 Lab Results")
            for result in lab_results[:10]:  # Show first 10 results
                with st.expander(f"{result.get('test_name', 'Unknown Test')} - {result.get('status', 'Unknown')}"):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.write(f"**Value:** {result.get('value', 'N/A')} {result.get('unit', '')}")
                        st.write(f"**Normal Range:** {result.get('normal_range', 'N/A')}")
                    with col2:
                        st.write(f"**Status:** {result.get('status', 'Unknown')}")
                        st.write(f"**Clinical Significance:** {result.get('clinical_significance', 'N/A')}")

        # Critical Findings
        critical_findings = extracted_data.get('critical_findings', [])
        if critical_findings:
            st.subheader("🚨 Critical Findings")
            for finding in critical_findings:
                st.error(f"**{finding.get('test_name', 'Unknown')}**: {finding.get('clinical_concern', 'Requires attention')}")
                st.write(f"Action needed: {finding.get('action_needed', 'Consult your healthcare provider')}")

        # AI Insights
        ai_insights = extracted_data.get('ai_insights', {})
        if ai_insights.get('key_observations'):
            st.subheader("🔍 Key Observations")
            for observation in ai_insights.get('key_observations', []):
                st.info(f"• {observation}")

        # Recommendations button
        st.subheader("💡 Next Steps")
        if st.button("🧠 Generate Personalized Recommendations"):
            st.session_state.generate_recommendations = True
            st.rerun()

    def process_bulk_reports(self, report_ids: List[str], user_id: str) -> Dict[str, Any]:
        """Process multiple reports in parallel"""
        results = {
            "successful_reports": [],
            "failed_reports": [],
            "total_reports": len(report_ids),
            "processing_start_time": datetime.utcnow()
        }

        st.write(f"🚀 Starting bulk processing of {len(report_ids)} reports...")

        # Create progress tracking
        progress_bar = st.progress(0)
        status_container = st.container()

        # Process reports sequentially for better user experience
        for i, report_id in enumerate(report_ids):
            with status_container:
                st.write(f"Processing report {i+1} of {len(report_ids)}...")

                result = self.process_single_report(report_id, user_id)

                if result["success"]:
                    results["successful_reports"].append({
                        "report_id": report_id,
                        "health_score": result.get("health_score"),
                        "critical_findings": result.get("critical_findings_count", 0)
                    })
                else:
                    results["failed_reports"].append({
                        "report_id": report_id,
                        "error": result.get("error", "Unknown error")
                    })

                # Update progress
                progress_bar.progress((i + 1) / len(report_ids))

        # Clean up UI
        progress_bar.empty()
        status_container.empty()

        results["processing_end_time"] = datetime.utcnow()
        results["total_processing_time"] = (results["processing_end_time"] - results["processing_start_time"]).total_seconds()

        return results

    def generate_comprehensive_recommendations(self, user_id: str) -> Dict[str, Any]:
        """Generate AI recommendations based on all user's health data"""
        try:
            # Get comprehensive health data
            st.write("📊 **Step 1:** Gathering your complete health history...")
            health_data = self.storage_manager.get_comprehensive_health_data(user_id)

            print(f"DEBUG: Health data gathered, latest findings: {len(health_data.get('latest_findings', []))}")  # DEBUG

            # Generate recommendations using Google AI
            st.write("🧠 **Step 2:** Google AI is creating personalized recommendations...")

            with st.spinner("Analyzing your health patterns and generating recommendations..."):
                recommendations = self.ai_client.generate_recommendations(
                    patient_data=health_data,
                    health_history=health_data.get('health_scores', [])
                )

            if 'error' in recommendations:
                return {"success": False, "error": recommendations['error']}

            # Save recommendations
            st.write("💾 **Step 3:** Saving your personalized recommendations...")
            save_success = self.storage_manager.save_recommendations(user_id, recommendations)

            if not save_success:
                return {"success": False, "error": "Failed to save recommendations"}

            st.write("✅ **Complete!** Your personalized recommendations are ready.")

            # Display recommendations immediately
            self._display_recommendations(recommendations)

            return {
                "success": True,
                "recommendations": recommendations,
                "based_on_reports": len(health_data.get('latest_findings', [])),
                "health_timeline_days": len(health_data.get('health_timeline', [])),
                "trends_analyzed": len(health_data.get('trends', {}))
            }

        except Exception as e:
            st.error(f"Recommendation generation failed: {str(e)}")
            print(f"DEBUG: Recommendation error: {str(e)}")  # DEBUG
            return {"success": False, "error": str(e)}

    def _display_recommendations(self, recommendations: Dict):
        """Display recommendations to the user"""
        st.subheader("💡 Your Personalized Recommendations")

        # Immediate Actions
        if recommendations.get('immediate_actions'):
            st.subheader("🚨 Immediate Actions (Next 1-2 weeks)")
            for action in recommendations['immediate_actions']:
                st.error(f"• {action}")

        # Short-term Goals
        if recommendations.get('short_term_goals'):
            st.subheader("🎯 Short-term Goals (1-3 months)")
            for goal in recommendations['short_term_goals']:
                st.warning(f"• {goal}")

        # Long-term Strategy
        if recommendations.get('long_term_strategy'):
            st.subheader("🎗️ Long-term Strategy (6-12 months)")
            for strategy in recommendations['long_term_strategy']:
                st.info(f"• {strategy}")

        # Nutrition
        if recommendations.get('nutrition'):
            st.subheader("🥗 Nutrition Recommendations")
            for nutrition in recommendations['nutrition']:
                st.success(f"• {nutrition}")

        # Exercise
        if recommendations.get('exercise'):
            st.subheader("🏃‍♂️ Exercise & Lifestyle")
            for exercise in recommendations['exercise']:
                st.success(f"• {exercise}")

        # Monitoring
        if recommendations.get('monitoring'):
            st.subheader("📊 Monitoring & Follow-up")
            for monitor in recommendations['monitoring']:
                st.info(f"• {monitor}")

    def _update_report_status(self, report_id: str, status: str):
        """Update report processing status"""
        session = next(db_manager.get_db())
        try:
            # FIXED: Use proper SQLAlchemy 2.0 update syntax
            update_values = {
                "status": status,
            }

            if status == "processing":
                update_values["processing_started_at"] = datetime.now(timezone.utc).isoformat()
            elif status in ["processed", "failed"]:
                update_values["processing_completed_at"] = datetime.now(timezone.utc).isoformat()

            result = session.execute(
                update(Report)
                .where(Report.id == report_id)
                .values(**update_values)
            )

            session.commit()
            print(f"DEBUG: Updated report {report_id} status to {status}")  # DEBUG

        except Exception as e:
            session.rollback()
            st.error(f"Failed to update report status: {str(e)}")
            print(f"DEBUG: Status update error: {str(e)}")  # DEBUG
        finally:
            session.close()

    def _get_report_info(self, report_id: str) -> Optional[Dict[str, Any]]:
        """Get report information from database"""
        session = next(db_manager.get_db())
        try:
            report = session.query(Report).filter(Report.id == report_id).first()
            if report:
                return {
                    "id": report.id,
                    "filename": report.filename,
                    "file_path": report.file_path,
                    "file_type": report.file_type,
                    "upload_date": report.upload_date
                }
            return None
        finally:
            session.close()

    def _create_extraction_summary(self, extracted_data: Dict) -> Dict[str, Any]:
        """Create summary of extraction results"""
        summary = {
            "total_lab_tests": len(extracted_data.get('lab_results', [])),
            "critical_findings": len(extracted_data.get('critical_findings', [])),
            "missing_tests_suggested": len(extracted_data.get('missing_tests', [])),
            "health_score": extracted_data.get('health_score_components', {}).get('overall_health_score', 0),
            "extraction_quality": "High" if extracted_data.get('_metadata', {}).get('credibility_score', 0) > 70 else "Medium"
        }

        # Categorize lab results by status
        lab_results = extracted_data.get('lab_results', [])
        status_counts = {"Normal": 0, "High": 0, "Low": 0, "Critical": 0}
        for result in lab_results:
            status = result.get('status', 'Unknown')
            if status in status_counts:
                status_counts[status] += 1

        summary["test_status_breakdown"] = status_counts
        return summary

# Global data extraction engine instance
extraction_engine = DataExtractionEngine()