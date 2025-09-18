import streamlit as st
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import io
from typing import Dict, Any, Optional

def analyze_dosage(med: Dict[str, Any], standard_dosage: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Analyze if the dosage is within safe limits."""
    result = {
        "is_high": False,
        "warning": None,
        "daily_total": 0,
        "max_recommended": 0,
        "percentage": 0
    }
    
    # Calculate total daily dosage
    if med.get("strength_mg") and med.get("frequency_per_day") and med.get("dose_per_intake"):
        daily_total = med["strength_mg"] * med["frequency_per_day"] * med["dose_per_intake"]
        result["daily_total"] = daily_total
        
        # If we have standard dosage information
        if standard_dosage and standard_dosage.get("max_daily_mg"):
            max_daily = standard_dosage["max_daily_mg"]
            result["max_recommended"] = max_daily
            result["percentage"] = (daily_total / max_daily) * 100
            
            if daily_total > max_daily:
                result["is_high"] = True
                result["warning"] = f"⚠️ Current daily dose ({daily_total}mg) exceeds maximum recommended dose ({max_daily}mg)"
            elif daily_total > (max_daily * 0.8):
                result["warning"] = f"⚡ Current daily dose ({daily_total}mg) is approaching maximum recommended dose ({max_daily}mg)"
    
    return result

def create_dosage_chart(med_name: str, daily_dose: float, max_recommended: float) -> Optional[bytes]:
    """Create a pie chart showing dosage comparison."""
    if not max_recommended:
        return None
        
    percentage = (daily_dose / max_recommended) * 100
    remaining = max(0, 100 - percentage)
    
    # Use Streamlit's style
    plt.style.use('seaborn')
    
    # Create figure with dark theme compatible colors
    fig, ax = plt.subplots(figsize=(10, 7), facecolor='none')
    ax.set_facecolor('none')
    
    # Data
    if percentage > 100:
        # Show overdose
        sizes = [100, percentage - 100]
        labels = ['Maximum Recommended', 'Excess Dose']
        colors = ['#ff6b6b', '#c92a2a']  # Red shades
        explode = (0, 0.1)  # Explode the excess slice
    else:
        # Show normal dosage
        sizes = [percentage, remaining]
        labels = ['Current Dosage', 'Remaining Safe Range']
        colors = ['#4dabf7', '#37b24d']  # Blue and green
        explode = (0.1, 0)  # Explode the current dosage slice
    
    # Create pie chart with improved styling
    patches, texts, autotexts = ax.pie(sizes, 
                                     explode=explode,
                                     labels=labels, 
                                     colors=colors, 
                                     autopct='%1.1f%%',
                                     startangle=90,
                                     pctdistance=0.85,
                                     wedgeprops={'width': 0.5, 'edgecolor': 'white', 'linewidth': 2})
    
    # Enhance text properties
    plt.setp(autotexts, size=10, weight="bold")
    plt.setp(texts, size=12)
    
    # Add title with improved styling
    plt.title(f'Daily Dosage Analysis for {med_name}', 
             pad=20, 
             size=14,
             weight='bold')
    
    # Add legend with enhanced positioning
    plt.legend(patches, 
              labels,
              title="Dosage Breakdown",
              loc="center left",
              bbox_to_anchor=(1, 0, 0.5, 1))
    
    # Ensure the plot is scaled properly
    plt.tight_layout()
    
    # Save to buffer with transparency
    buf = io.BytesIO()
    plt.savefig(buf, 
                format='png',
                bbox_inches='tight',
                dpi=300,
                transparent=True)
    buf.seek(0)
    plt.close()
    
    return buf

def display_dosage_analysis(med: Dict[str, Any], standard_dosage: Optional[Dict[str, Any]] = None) -> None:
    """Display dosage analysis with visualization."""
    # Get dosage analysis
    analysis = analyze_dosage(med, standard_dosage)
    
    if not analysis["daily_total"]:
        st.info("Unable to calculate daily dosage - missing strength or frequency information")
        return
    
    # Create columns for layout
    col1, col2 = st.columns([2, 3])
    
    with col1:
        # Show current dosage info
        st.markdown("### 💊 Dosage Analysis")
        st.markdown(f"""
        **Daily Dosage**
        - Current total: {analysis['daily_total']}mg
        - Maximum safe: {analysis['max_recommended'] or 'Unknown'}mg
        """)
        
        # Display warning if dosage is high
        if analysis["warning"]:
            if analysis["is_high"]:
                st.error(analysis["warning"])
            else:
                st.warning(analysis["warning"])
    
    with col2:
        # Show pie chart visualization
        if analysis["max_recommended"]:
            chart = create_dosage_chart(
                med.get("name_display", med.get("name", "Medication")),
                analysis["daily_total"],
                analysis["max_recommended"]
            )
            if chart:
                st.image(chart, use_column_width=True)

            # --- Statistical Bar Graph ---
            import numpy as np
            import matplotlib.pyplot as plt
            percent = min(analysis["percentage"], 150)  # Cap at 150% for display
            fig, ax = plt.subplots(figsize=(6, 1.2))
            ax.barh(["Dosage Taken"], [percent], color="#4dabf7" if percent <= 100 else "#ff6b6b")
            ax.barh(["Dosage Taken"], [100], color="#37b24d", alpha=0.2, left=0)
            ax.set_xlim(0, 150)
            ax.set_xlabel("% of Maximum Recommended Dosage")
            ax.set_yticks([])
            ax.set_title("Dosage Percentage (out of 100%)", fontsize=10)
            for spine in ["top", "right", "left"]:
                ax.spines[spine].set_visible(False)
            for i, v in enumerate([percent]):
                ax.text(v + 2, i, f"{v:.1f}%", color="#333", va="center", fontsize=10)
            st.pyplot(fig)
        else:
            st.info("⚠️ No standard dosage information available for comparison")

# Common maximum daily dosages for frequently used medications (in mg)
COMMON_MAX_DOSAGES = {
    "paracetamol": {"max_daily_mg": 4000},
    "ibuprofen": {"max_daily_mg": 3200},
    "aspirin": {"max_daily_mg": 4000},
    "acetaminophen": {"max_daily_mg": 4000},
    "amoxicillin": {"max_daily_mg": 3000},
    "metformin": {"max_daily_mg": 2000},
    "omeprazole": {"max_daily_mg": 40},
    "lisinopril": {"max_daily_mg": 40},
    "amlodipine": {"max_daily_mg": 10},
    "metoprolol": {"max_daily_mg": 400},
    "simvastatin": {"max_daily_mg": 40},
    "atorvastatin": {"max_daily_mg": 80},
}
