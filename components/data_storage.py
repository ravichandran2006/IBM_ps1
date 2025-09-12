import streamlit as st
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import desc, and_, update, text  # FIXED: Added missing imports
from config.database import db_manager
from database.models import User, UserProfile, Report, ExtractedData, HealthTimeline, Recommendation

class DataStorageManager:
    def __init__(self):
        self.db = db_manager

    def save_extracted_data(self, report_id: str, user_id: str, extracted_data: Dict) -> bool:
        """Save AI-extracted data to database"""
        session = next(self.db.get_db())
        try:
            # Create ExtractedData record
            extraction_record = ExtractedData(
            report_id=report_id,
            user_id=user_id,
            lab_results=extracted_data.get('lab_results', []),
            critical_findings=extracted_data.get('critical_findings', []),
            missing_tests=extracted_data.get('missing_tests', []),
            health_score=extracted_data.get('health_score_components', {}).get('overall_health_score'),
            ai_analysis=extracted_data.get('raw_analysis', ""),
                citations=extracted_data.get('_metadata', {}).get('citations', []),
                extraction_model=extracted_data.get('_metadata', {}).get('model', "unknown"),
                credibility_score=extracted_data.get('_metadata', {}).get('credibility_score', 0),
            )

            session.add(extraction_record)

            # FIXED: Update report status using proper SQLAlchemy 2.0 syntax
            session.execute(
                update(Report)
                .where(Report.id == report_id)
                .values(
                    status="processed",
                    processing_completed_at=datetime.utcnow()
                )
            )

            # Save individual lab results to health timeline
            self._save_to_health_timeline(session, user_id, report_id, extracted_data.get('lab_results', []))

            session.commit()
            return True

        except Exception as e:
            session.rollback()
            st.error(f"Failed to save extracted data: {str(e)}")
            print(f"DEBUG: Save extracted data error: {str(e)}")  # DEBUG
            return False
        finally:
            session.close()

    def _save_to_health_timeline(self, session: Session, user_id: str, report_id: str, lab_results: List[Dict]):
        """Save lab results to health timeline for trend tracking"""
        for result in lab_results:
            # Extract numeric value for trending
            numeric_value = self._extract_numeric_value(result.get('value', ''))

            timeline_entry = HealthTimeline(
                user_id=user_id,
                report_id=report_id,
                test_name=result.get('test_name', ''),
                test_category=result.get('department', 'unknown'),
                value=result.get('value', ''),
                numeric_value=numeric_value,
                unit=result.get('unit', ''),
                normal_range=result.get('normal_range', ''),
                status=result.get('status', 'unknown'),
                test_date=datetime.utcnow(),  # Will be updated with actual report date if available
                trend='stable'  # Will be calculated later
            )
            session.add(timeline_entry)

    def _extract_numeric_value(self, value_str: str) -> Optional[float]:
        """Extract numeric value from string for trending"""
        import re
        try:
            # Remove non-numeric characters except decimal point
            numeric_match = re.search(r'(\d+\.?\d*)', str(value_str))
            if numeric_match:
                return float(numeric_match.group(1))
        except:
            pass
        return None

    def get_user_reports(self, user_id: str, limit: int = 10) -> List[Dict]:
        """Get user's reports with extraction status"""
        session = next(self.db.get_db())
        try:
            reports = session.query(Report).filter(
                Report.user_id == user_id
            ).order_by(desc(Report.upload_date)).limit(limit).all()

            result = []
            for report in reports:
                # Get associated extracted data
                extraction = session.query(ExtractedData).filter(
                    ExtractedData.report_id == report.id
                ).first()

                # FIXED: Handle potential None values for datetime fields
                processing_time = None
                # NEW: Explicit None checks eliminate Column truthiness errors
            if report.processing_completed_at is not None and report.processing_started_at is not None:
                processing_time = (report.processing_completed_at - report.processing_started_at).total_seconds()


                result.append({
                    'id': report.id,
                    'filename': report.filename,
                    'file_type': report.file_type,
                    'upload_date': report.upload_date.strftime('%Y-%m-%d %H:%M'),
                    'status': report.status,
                    'health_score': extraction.health_score if extraction else None,
                    'has_critical_findings': bool(extraction and extraction.critical_findings),
                    'processing_time': processing_time
                })

            return result
        finally:
            session.close()

    def get_health_timeline(self, user_id: str, test_name: Optional[str] = None, days: int = 365) -> List[Dict]:
        """Get health timeline data for trending"""
        from datetime import timezone
        import pandas as pd

        session = next(self.db.get_db())
        try:
            query = session.query(HealthTimeline).filter(
                HealthTimeline.user_id == user_id,
                HealthTimeline.test_date >= datetime.now(timezone.utc) - timedelta(days=days)
            )

            if test_name:
                query = query.filter(HealthTimeline.test_name == test_name)

            timeline_data = query.order_by(HealthTimeline.test_date).all()

            # Convert result to list of dicts
            records = []
            for entry in timeline_data:
                records.append({
                    'test_name': entry.test_name,
                    'value': entry.value,
                    'numeric_value': entry.numeric_value,
                    'unit': entry.unit,
                    'status': entry.status,
                    'test_date': entry.test_date.strftime('%Y-%m-%d'),
                    'trend': entry.trend
                })

            # Remove or aggregate duplicates here
            df = pd.DataFrame(records)
            if not df.empty:
                # Group by 'test_name' and 'test_date', aggregate numeric_value by mean (or other logic)
                df_agg = df.groupby(['test_name', 'test_date'], as_index=False).agg({
                    'value': 'last',          # or 'first'
                    'numeric_value': 'mean',  # average numeric value
                    'unit': 'last',
                    'status': 'last',
                    'trend': 'last'
                })

                # Return as list of dicts
                return df_agg.to_dict(orient='records')
            else:
                return []

        finally:
            session.close()


    def calculate_health_trends(self, user_id: str) -> Dict[str, Any]:
        """Calculate health trends and patterns"""
        session = next(self.db.get_db())
        try:
            # Get last 6 months of data
            six_months_ago = datetime.utcnow() - timedelta(days=180)
            timeline_data = session.query(HealthTimeline).filter(
                and_(
                    HealthTimeline.user_id == user_id,
                    HealthTimeline.test_date >= six_months_ago,
                    HealthTimeline.numeric_value.isnot(None)
                )
            ).order_by(HealthTimeline.test_date).all()

            trends = {}
            test_groups = {}

            # Group by test name
            for entry in timeline_data:
                test_name = entry.test_name
                if test_name not in test_groups:
                    test_groups[test_name] = []
                test_groups[test_name].append({
                    'value': entry.numeric_value,
                    'date': entry.test_date,
                    'status': entry.status
                })

            # Calculate trends for each test
            for test_name, values in test_groups.items():
                if len(values) >= 2:
                    # Sort by date
                    values.sort(key=lambda x: x['date'])

                    # Calculate trend
                    first_value = values[0]['value']
                    last_value = values[-1]['value']

                    if last_value > first_value * 1.1:
                        trend = 'improving' if test_name.lower() in ['hemoglobin', 'hdl'] else 'concerning'
                    elif last_value < first_value * 0.9:
                        trend = 'declining' if test_name.lower() in ['hemoglobin', 'hdl'] else 'improving'
                    else:
                        trend = 'stable'

                    trends[test_name] = {
                        'trend': trend,
                        'first_value': first_value,
                        'last_value': last_value,
                        'change_percent': ((last_value - first_value) / first_value) * 100,
                        'data_points': len(values)
                    }

            return trends
        finally:
            session.close()

    def get_comprehensive_health_data(self, user_id: str) -> Dict[str, Any]:
        """Get comprehensive health data for AI recommendations"""
        session = next(self.db.get_db())
        try:
            # Get user profile
            profile = session.query(UserProfile).filter(UserProfile.user_id == user_id).first()

            # Get latest extracted data (last 3 reports)
            latest_extractions = session.query(ExtractedData).filter(
                ExtractedData.user_id == user_id
            ).order_by(desc(ExtractedData.extracted_at)).limit(3).all()

            # Get health timeline
            timeline = self.get_health_timeline(user_id, days=180)

            # Get trends
            trends = self.calculate_health_trends(user_id)

            # Compile comprehensive data
            comprehensive_data = {
                'profile': {
                    'name': profile.name if profile else 'Unknown',
                    'age': profile.age if profile else 0,
                    'gender': profile.gender if profile else 'Unknown',
                    'height': profile.height if profile else '',
                    'weight': profile.weight if profile else '',
                    'chronic_conditions': profile.chronic_conditions if profile else [],
                    'allergies': profile.allergies if profile else '',
                    'family_history': profile.family_history if profile else ''
                },
                'latest_findings': [],
                'health_timeline': timeline,
                'trends': trends,
                'health_scores': []
            }

            # Add latest extractions
            for extraction in latest_extractions:
                comprehensive_data['latest_findings'].append({
                    'extraction_date': extraction.extracted_at.strftime('%Y-%m-%d'),
                    'lab_results': extraction.lab_results,
                    'critical_findings': extraction.critical_findings,
                    'health_score': extraction.health_score,
                    'credibility_score': extraction.credibility_score
                })

                # FIXED: Handle potential None values
                if extraction.health_score is not None:
                    comprehensive_data['health_scores'].append({
                        'date': extraction.extracted_at.strftime('%Y-%m-%d'),
                        'score': extraction.health_score
                    })

            return comprehensive_data
        finally:
            session.close()

    def save_recommendations(self, user_id: str, recommendations: Dict) -> bool:
        """Save AI-generated recommendations"""
        session = next(self.db.get_db())
        try:
            # Parse recommendations and save individually
            rec_types = ['immediate_actions', 'short_term_goals', 'long_term_strategy', 'nutrition', 'exercise', 'monitoring']

            for rec_type in rec_types:
                if rec_type in recommendations:
                    rec_data = recommendations[rec_type]
                    if isinstance(rec_data, list):
                        for item in rec_data:
                            self._create_recommendation_record(session, user_id, rec_type, item)
                    elif isinstance(rec_data, str):
                        self._create_recommendation_record(session, user_id, rec_type, rec_data)

            session.commit()
            return True

        except Exception as e:
            session.rollback()
            st.error(f"Failed to save recommendations: {str(e)}")
            print(f"DEBUG: Save recommendations error: {str(e)}")  # DEBUG
            return False
        finally:
            session.close()

    def _create_recommendation_record(self, session: Session, user_id: str, rec_type: str, content):
        """Create individual recommendation record"""
        if isinstance(content, dict):
            title = content.get('title', f"{rec_type.title()} Recommendation")
            description = content.get('description', str(content))
            priority = content.get('priority', 'medium')
        else:
            title = f"{rec_type.title()} Recommendation"
            description = str(content)
            priority = 'medium'

        recommendation = Recommendation(
            user_id=user_id,
            recommendation_type=rec_type,
            priority=priority,
            title=title,
            description=description
        )
        session.add(recommendation)

    def get_user_recommendations(self, user_id: str, active_only: bool = True) -> List[Dict]:
        """Get user's active recommendations"""
        session = next(self.db.get_db())
        try:
            query = session.query(Recommendation).filter(Recommendation.user_id == user_id)

            if active_only:
                query = query.filter(Recommendation.is_active == True)

            recommendations = query.order_by(
                Recommendation.priority.desc(),
                desc(Recommendation.generated_at)
            ).all()

            result = []
            for rec in recommendations:
                result.append({
                    'id': rec.id,
                    'type': rec.recommendation_type,
                    'priority': rec.priority,
                    'title': rec.title,
                    'description': rec.description,
                    'generated_at': rec.generated_at.strftime('%Y-%m-%d'),
                    'acknowledged': rec.user_acknowledged
                })

            return result
        finally:
            session.close()

# Global data storage manager instance
data_storage_manager = DataStorageManager()