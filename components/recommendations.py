import streamlit as st
import pandas as pd  # FIXED: Added pandas import
from datetime import datetime, timedelta
from typing import Dict, List, Any
from sqlalchemy import update  # FIXED: Added update import
from components.data_storage import data_storage_manager
from database.models import Recommendation

class RecommendationManager:
    def __init__(self):
        self.storage_manager = data_storage_manager
    
    def show_recommendations_interface(self, user_id: str):
        """Display comprehensive recommendations interface"""
        
        st.header("💡 Your Personalized Health Recommendations")
        
        # Get user's recommendations
        recommendations = self.storage_manager.get_user_recommendations(user_id)
        
        if not recommendations:
            st.info("🔍 No recommendations available yet. Upload your medical reports to get personalized recommendations!")
            return
        
        # Group recommendations by type and priority
        grouped_recs = self._group_recommendations(recommendations)
        
        # Show recommendation summary
        self._show_recommendation_summary(grouped_recs)
        
        # Show recommendations by category
        self._show_recommendations_by_category(grouped_recs, user_id)
    
    def _group_recommendations(self, recommendations: List[Dict]) -> Dict[str, Dict[str, List[Dict]]]:
        """Group recommendations by type and priority"""
        grouped = {}
        
        for rec in recommendations:
            rec_type = rec['type']
            priority = rec['priority']
            
            if rec_type not in grouped:
                grouped[rec_type] = {'high': [], 'medium': [], 'low': []}
            
            grouped[rec_type][priority].append(rec)
        
        return grouped
    
    def _show_recommendation_summary(self, grouped_recs: Dict):
        """Show overview of recommendations"""
        st.subheader("📊 Recommendation Overview")
        
        # Count recommendations by priority
        priority_counts = {'high': 0, 'medium': 0, 'low': 0}
        total_recommendations = 0
        
        for rec_type, priorities in grouped_recs.items():
            for priority, recs in priorities.items():
                priority_counts[priority] += len(recs)
                total_recommendations += len(recs)
        
        # Display summary metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Recommendations", total_recommendations)
        
        with col2:
            st.metric("🔴 High Priority", priority_counts['high'])
        
        with col3:
            st.metric("🟡 Medium Priority", priority_counts['medium'])
        
        with col4:
            st.metric("🟢 Low Priority", priority_counts['low'])
        
        # Progress tracking
        if total_recommendations > 0:
            acknowledged_count = sum(1 for rec_type in grouped_recs.values() 
                                   for priorities in rec_type.values() 
                                   for rec in priorities if rec.get('acknowledged', False))
            
            progress = acknowledged_count / total_recommendations
            st.progress(progress)
            st.write(f"📈 Progress: {acknowledged_count}/{total_recommendations} recommendations reviewed ({progress*100:.1f}%)")
    
    def _show_recommendations_by_category(self, grouped_recs: Dict, user_id: str):
        """Display recommendations organized by category"""
        
        # Category configurations
        categories = {
            'immediate_actions': {
                'title': '🚨 Immediate Actions',
                'description': 'Actions to take within the next 1-2 weeks',
                'color': 'red',
                'expanded': True
            },
            'short_term_goals': {
                'title': '🎯 Short-term Goals',
                'description': '1-3 month health targets',
                'color': 'orange',
                'expanded': True
            },
            'long_term_strategy': {
                'title': '🎗️ Long-term Health Strategy',
                'description': '6-12 month health planning',
                'color': 'blue',
                'expanded': False
            },
            'nutrition': {
                'title': '🥗 Nutrition Recommendations',
                'description': 'Dietary guidance and meal planning',
                'color': 'green',
                'expanded': False
            },
            'exercise': {
                'title': '🏃‍♂️ Exercise & Lifestyle',
                'description': 'Physical activity and lifestyle modifications',
                'color': 'purple',
                'expanded': False
            },
            'monitoring': {
                'title': '📊 Monitoring & Follow-up',
                'description': 'Tests and health tracking schedule',
                'color': 'teal',
                'expanded': False
            }
        }
        
        # Display each category
        for category_key, category_config in categories.items():
            if category_key in grouped_recs:
                self._show_category_recommendations(
                    category_key,
                    category_config,
                    grouped_recs[category_key],
                    user_id
                )
    
    def _show_category_recommendations(self, category_key: str, category_config: Dict, 
                                     recommendations: Dict[str, List[Dict]], user_id: str):
        """Display recommendations for a specific category"""
        
        # Count total recommendations in this category
        total_in_category = sum(len(recs) for recs in recommendations.values())
        
        if total_in_category == 0:
            return
        
        with st.expander(f"{category_config['title']} ({total_in_category})", 
                        expanded=category_config['expanded']):
            
            st.write(f"*{category_config['description']}*")
            
            # Show high priority first, then medium, then low
            for priority in ['high', 'medium', 'low']:
                if priority in recommendations and recommendations[priority]:
                    self._show_priority_group(priority, recommendations[priority], user_id)
    
    def _show_priority_group(self, priority: str, recommendations: List[Dict], user_id: str):
        """Display recommendations for a specific priority level"""
        
        priority_colors = {
            'high': '🔴',
            'medium': '🟡', 
            'low': '🟢'
        }
        
        priority_labels = {
            'high': 'High Priority',
            'medium': 'Medium Priority',
            'low': 'Low Priority'
        }
        
        if recommendations:
            st.write(f"**{priority_colors[priority]} {priority_labels[priority]}**")
            
            for i, rec in enumerate(recommendations):
                self._show_individual_recommendation(rec, user_id, f"{priority}_{i}")
    
    def _show_individual_recommendation(self, recommendation: Dict, user_id: str, unique_key: str):
        """Display individual recommendation with interaction options"""
        
        # Create container for the recommendation
        rec_container = st.container()
        
        with rec_container:
            col1, col2 = st.columns([4, 1])
            
            with col1:
                st.write(f"**{recommendation['title']}**")
                st.write(recommendation['description'])
                
                # Show generation date
                st.caption(f"Generated on {recommendation['generated_at']}")
            
            with col2:
                # Acknowledgment checkbox
                acknowledged = st.checkbox(
                    "Done ✅",
                    value=recommendation.get('acknowledged', False),
                    key=f"ack_{recommendation['id']}_{unique_key}",
                    help="Mark as completed/reviewed"
                )
                
                # Update acknowledgment status if changed
                if acknowledged != recommendation.get('acknowledged', False):
                    self._update_recommendation_acknowledgment(
                        recommendation['id'], 
                        acknowledged
                    )
                    st.rerun()
            
            st.divider()
    
    def _update_recommendation_acknowledgment(self, recommendation_id: str, acknowledged: bool):
        """Update recommendation acknowledgment status"""
        try:
            session = next(self.storage_manager.db.get_db())
            # FIXED: Use proper SQLAlchemy update
            session.execute(
                update(Recommendation)
                .where(Recommendation.id == recommendation_id)
                .values(user_acknowledged=acknowledged)
            )
            session.commit()
            
        except Exception as e:
            st.error(f"Failed to update recommendation: {str(e)}")
        finally:
            session.close()
    
    def show_health_insights_dashboard(self, user_id: str):
        """Show comprehensive health insights dashboard"""
        
        st.header("📈 Your Health Insights Dashboard")
        
        # Get comprehensive health data
        health_data = self.storage_manager.get_comprehensive_health_data(user_id)
        
        if not health_data['latest_findings']:
            st.info("Upload your medical reports to see detailed health insights!")
            return
        
        # Health score trend
        if health_data['health_scores']:
            st.subheader("🎯 Health Score Trend")
            
            scores_df = pd.DataFrame(health_data['health_scores'])
            scores_df['date'] = pd.to_datetime(scores_df['date'])
            
            st.line_chart(scores_df.set_index('date')['score'])
            
            # Current vs previous score
            if len(health_data['health_scores']) >= 2:
                current_score = health_data['health_scores'][-1]['score']
                previous_score = health_data['health_scores'][-2]['score']
                score_change = current_score - previous_score
                
                col1, col2 = st.columns(2)
                with col1:
                    st.metric("Current Health Score", 
                            f"{current_score}/100",
                            delta=f"{score_change:+.1f}")
                
                with col2:
                    if score_change > 0:
                        st.success("📈 Your health score is improving!")
                    elif score_change < 0:
                        st.warning("📉 Your health score has declined")
                    else:
                        st.info("📊 Your health score is stable")
        
        # Health trends analysis
        if health_data['trends']:
            st.subheader("📊 Health Parameter Trends")
            
            improving_tests = []
            concerning_tests = []
            stable_tests = []
            
            for test_name, trend_data in health_data['trends'].items():
                trend = trend_data['trend']
                if trend == 'improving':
                    improving_tests.append(f"{test_name} ({trend_data['change_percent']:+.1f}%)")
                elif trend == 'concerning':
                    concerning_tests.append(f"{test_name} ({trend_data['change_percent']:+.1f}%)")
                else:
                    stable_tests.append(test_name)
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.success("**📈 Improving**")
                for test in improving_tests:
                    st.write(f"✅ {test}")
                if not improving_tests:
                    st.write("*No improving trends detected*")
            
            with col2:
                st.warning("**⚠️ Needs Attention**")
                for test in concerning_tests:
                    st.write(f"⚠️ {test}")
                if not concerning_tests:
                    st.write("*No concerning trends detected*")
            
            with col3:
                st.info("**📊 Stable**")
                for test in stable_tests[:5]:  # Show first 5
                    st.write(f"📊 {test}")
                if len(stable_tests) > 5:
                    st.write(f"*... and {len(stable_tests)-5} more*")
        
        # Latest critical findings
        latest_findings = health_data['latest_findings'][0] if health_data['latest_findings'] else {}
        critical_findings = latest_findings.get('critical_findings', [])
        
        if critical_findings:
            st.subheader("🚨 Recent Critical Findings")
            
            for finding in critical_findings:
                st.error(f"**{finding.get('test_name', 'Unknown test')}**: {finding.get('clinical_concern', 'Requires attention')}")
                st.write(f"Current value: {finding.get('current_value', 'N/A')} | Normal range: {finding.get('normal_range', 'N/A')}")

# Global recommendation manager instance
recommendation_manager = RecommendationManager()
