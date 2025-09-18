import streamlit as st
from typing import List, Dict, Any
from pathlib import Path

from utils.file_processors import file_processor
from utils.drug_knowledge_base import get_display_name
from PIL import Image
import io
import numpy as np
import pytesseract
import cv2
from utils.medication_nlp import parse_prescription_text, normalize_medications, parse_patient_vitals, parse_patient_age
from utils.drug_knowledge_base import (
    get_known_drugs,
    check_drug_interactions,
    get_age_based_dosage_guidance,
    suggest_alternatives,
)
from components.user_profile import profile_manager


def _frequency_to_str(freq_per_day: float) -> str:
    if freq_per_day is None:
        return ""
    mapping = {1: "once daily", 2: "twice daily", 3: "three times daily", 4: "four times daily"}
    return mapping.get(int(freq_per_day), f"{freq_per_day}x daily")


def show_prescription_upload_interface(user_id: str) -> None:
    st.header("💊 Upload Prescription")
    
    # --- Pie Chart UI Placeholder ---
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    import streamlit as st
    st.markdown("#### Dosage Visualization (Demo)")
    fig, ax = plt.subplots(figsize=(3, 3))
    sizes = [60, 40]
    labels = ['Current Dosage', 'Remaining']
    colors = ['#4dabf7', '#37b24d']
    ax.pie(sizes, labels=labels, colors=colors, autopct='%1.1f%%', startangle=90, wedgeprops={'width': 0.5, 'edgecolor': 'white'})
    ax.set_title('Sample Dosage Pie Chart')
    st.pyplot(fig)

    user_profile = profile_manager.get_user_profile(user_id) or {}
    user_age = user_profile.get("age")

    st.caption("Upload a prescription (PDF/Image/TXT). We'll extract medications and analyze interactions and dosage.")

    uploaded = st.file_uploader("Upload prescription file", type=["pdf", "png", "jpg", "jpeg", "bmp", "txt"], accept_multiple_files=False)

    if not uploaded:
        st.info("Please upload a prescription to begin.")
        return

    # Save to a temp location inside app runtime, scoped by user_id
    temp_dir = Path(".streamlit_tmp") / str(user_id or "_tmp_user")
    temp_dir.mkdir(parents=True, exist_ok=True)
    file_path = temp_dir / uploaded.name
    with open(file_path, "wb") as f:
        f.write(uploaded.getbuffer())

    suffix = file_path.suffix.lower()
    # Show preview of uploaded file
    col1, col2 = st.columns([1, 2])
    with col1:
        st.markdown("### 📄 Uploaded File")
        if suffix in [".png", ".jpg", ".jpeg", ".bmp"]:
            image = Image.open(io.BytesIO(uploaded.getvalue()))
            st.image(image, use_column_width=True)
        elif suffix == ".pdf":
            st.markdown("PDF file uploaded")
        else:
            st.markdown("Text file uploaded")
    
    if suffix == ".txt":
        text_content = uploaded.getvalue().decode(errors="ignore")
        file_proc_result = {"success": True, "content": text_content, "method": "plain_text"}
    
    elif suffix in [".png", ".jpg", ".jpeg", ".bmp"]:
        try:
            from utils.image_processor import ImageProcessor
            processor = ImageProcessor()
            
            # Process image
            image = Image.open(io.BytesIO(uploaded.getvalue()))
            img_array = np.array(image)
            
            with st.spinner("Processing image with enhanced OCR..."):
                file_proc_result = processor.process_prescription_image(img_array)
                
                # Display structured data if available
                if file_proc_result.get("structured_data"):
                    with col2:
                        st.markdown("### 📊 Detected Table Structure")
                        table_data = file_proc_result["structured_data"]
                        st.table(table_data)
        
        except Exception as e:
            file_proc_result = {"success": False, "error": str(e)}
    
    else:
        with st.spinner("Processing PDF file..."):
            file_proc_result = file_processor.process_file(file_path)

    if not file_proc_result.get("success"):
        st.error(f"Failed to read file: {file_proc_result.get('error')}")
        return

    raw_text = file_proc_result.get("content", "")
    method = file_proc_result.get("method", "")
    confidence = file_proc_result.get("confidence", 0.0)

    with col2:
        st.markdown("### � Extracted Text")
        if method:
            st.markdown(f"*Extraction method: {method}*")
        if confidence:
            st.progress(confidence, text=f"Confidence: {confidence*100:.0f}%")
        
        edited_text = st.text_area(
            "Review and edit the extracted text if needed:",
            raw_text[:5000],
            height=200
        )
        
        if edited_text != raw_text:
            raw_text = edited_text  # Use the edited version for processing

    # NLP extraction
    extracted = parse_prescription_text(raw_text)
    meds = normalize_medications(extracted, known_drugs=get_known_drugs())
    vitals = parse_patient_vitals(raw_text)
    age_from_text = parse_patient_age(raw_text)
    if age_from_text and (not user_age):
        user_age = age_from_text

    if not meds:
        st.info("No medications detected automatically. You can add medications manually below.")
        
        st.markdown("### 🔄 Add Medications")
        
        # Create columns for manual entry
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("#### Add New Medication")
            # Free text entry for any medication
            manual_name = st.text_input(
                "Medicine Name",
                help="Enter the medicine name exactly as written in prescription"
            ).strip()
            
            manual_strength = st.number_input(
                "Strength (mg)", 
                min_value=0, 
                max_value=10000, 
                value=0,
                help="Enter the medication strength in milligrams"
            )
            
            freq_options = {
                "": "Select frequency",
                "1": "Once daily (OD)",
                "2": "Twice daily (BD)",
                "3": "Three times daily (TID)",
                "4": "Four times daily (QID)",
                "0.5": "Every other day",
                "7": "Once weekly"
            }
            
            manual_freq = st.selectbox(
                "Frequency",
                options=list(freq_options.keys()),
                format_func=lambda x: freq_options.get(x, x)
            )
            
            duration = st.number_input(
                "Duration (days)",
                min_value=0,
                max_value=365,
                value=30,
                help="How long to take the medication"
            )
            
            if st.button("➕ Add Medication", type="primary"):
                if manual_name and manual_strength and manual_freq:
                    # Convert frequency text to number
                    freq_value = float(manual_freq) if manual_freq else None
                    
                    new_med = {
                        "name": manual_name,
                        "name_display": manual_name,  # Use exact name as entered
                        "strength_mg": manual_strength,
                        "frequency_per_day": freq_value,
                        "duration_days": duration,
                        "dose_per_intake": 1
                    }
                    
                    # Show dosage analysis immediately
                    from components.dosage_analysis import display_dosage_analysis, COMMON_MAX_DOSAGES
                    
                    # Try to find standard dosage info (case-insensitive)
                    standard_dosage = None
                    for known_med, dosage_info in COMMON_MAX_DOSAGES.items():
                        if manual_name.lower().replace(" ", "") in known_med.lower().replace(" ", ""):
                            standard_dosage = dosage_info
                            break
                    
                    display_dosage_analysis(new_med, standard_dosage)
                    
                    if not meds:
                        meds = [new_med]
                    else:
                        meds.append(new_med)
                    # Show dosage analysis in a container
                    with st.container():
                        st.markdown("---")
                        from components.dosage_analysis import display_dosage_analysis, COMMON_MAX_DOSAGES
                        
                        # Try to find standard dosage info (case-insensitive)
                        standard_dosage = None
                        med_name_normalized = manual_name.lower().replace(" ", "")
                        for known_med, dosage_info in COMMON_MAX_DOSAGES.items():
                            if med_name_normalized in known_med.lower().replace(" ", ""):
                                standard_dosage = dosage_info
                                break
                        
                        display_dosage_analysis(new_med, standard_dosage)
                        st.markdown("---")
                    
                    st.success(f"✅ Added {new_med['name_display']}")
                    if not standard_dosage:
                        st.info("ℹ️ No standard dosage information available for this medication. Please consult your healthcare provider.")
                    st.rerun()
                else:
                    st.warning("⚠️ Please fill in all required fields") 
        if st.button("Add medicine") and manual_name and manual_strength > 0:
            freq_map = {"": None, "once daily": 1, "twice daily": 2, "three times daily": 3, "four times daily": 4}
            meds = [{
                "name": manual_name.lower(),
                "name_display": manual_name,
                "strength_mg": int(manual_strength),
                "dose_per_intake": 1,
                "frequency_per_day": freq_map.get(manual_freq),
                "duration_days": None,
            }]

    # Display patient vitals if present
    st.subheader("🧍 Patient Vitals")
    has_any_vital = any([
        vitals.get("weight_kg"),
        vitals.get("heart_rate_bpm"),
        vitals.get("temperature_c"),
        vitals.get("blood_pressure"),
    ])
    if has_any_vital:
        vitals_rows = []
        if vitals.get("weight_kg") is not None:
            vitals_rows.append({"Metric": "Weight", "Value": f"{vitals['weight_kg']} kg"})
        if vitals.get("heart_rate_bpm") is not None:
            vitals_rows.append({"Metric": "Heart Rate", "Value": f"{vitals['heart_rate_bpm']} bpm"})
        if vitals.get("temperature_c") is not None:
            vitals_rows.append({"Metric": "Temperature", "Value": f"{vitals['temperature_c']} °C"})
        if vitals.get("blood_pressure") is not None:
            bp = vitals["blood_pressure"]
            vitals_rows.append({"Metric": "Blood Pressure", "Value": f"{bp['systolic']}/{bp['diastolic']} mmHg"})
        import pandas as pd
        st.table(pd.DataFrame(vitals_rows))
    else:
        st.caption("No vitals detected in the prescription text.")

    # Display extracted medications (only Name & Dosage as requested)
    st.subheader("🧾 Detected Medications")
    import pandas as pd
    table_rows = []
    if meds:
        for med in meds:
            name_disp = med.get("name_display", med.get("name"))
            strength = med.get("strength_mg")
            dose = med.get("dose_per_intake") or 1
            freq = med.get("frequency_per_day")
            freq_txt = _frequency_to_str(freq) if freq is not None else ""
            dosage_str = f"{strength} mg" if strength else ""
            if dose and dose != 1 and strength:
                dosage_str = f"{dose} × {dosage_str}"
            if freq_txt and dosage_str:
                dosage_str = f"{dosage_str}, {freq_txt}"
            table_rows.append({"Medicine": name_disp, "Dosage": dosage_str})
        st.table(pd.DataFrame(table_rows))
    else:
        st.caption("No medicines parsed. You can still see recommendations below if vitals are present.")

    st.divider()

    # Personalized Recommendations Section
    st.subheader("✅ Personalized Recommendations")
    
    # Get patient weight from vitals if available
    weight_kg = vitals.get("weight_kg")
    
    recommendations_summary: List[str] = []
    warnings: List[str] = []
    errors: List[str] = []
    infos: List[str] = []
    overall_ok = True

    # Check drug interactions
    interaction_list = check_drug_interactions([m.get("name") for m in meds if m.get("name")]) if meds else []
    if interaction_list:
        overall_ok = False
        st.error("⚠️ Drug Interactions Detected")
        
        # Display interactive visualization
        from components.drug_interactions import display_interaction_details
        display_interaction_details(interaction_list)
        
        for inter in interaction_list:
            errors.append(f"🔄 {inter['drug_a']} × {inter['drug_b']} ({inter['severity']})")
        
    # Age and weight based analysis
    if meds:
        if user_age is None:
            infos.append("ℹ️ Add your age in Profile for more personalized recommendations")
        
        if not weight_kg and user_age is not None and user_age < 12:
            infos.append("ℹ️ Adding weight information would help provide more accurate dosing for children")
        
        for med in meds:
            guidance = get_age_based_dosage_guidance(med.get("name"), user_age, weight_kg)
            if not guidance:
                continue
            
            name_disp = med.get("name_display", med.get("name"))
            
            # Warning about contraindications
            if guidance.get("contraindications"):
                st.warning(f"⚠️ Important considerations for {name_disp}:")
                for contra in guidance["contraindications"]:
                    st.write(f"- {contra}")
            
            # Dosage analysis
            recommended = guidance.get("recommended")
            if recommended and isinstance(recommended, dict):
                current_total_daily = None
                if med.get("strength_mg") and med.get("dose_per_intake") and med.get("frequency_per_day"):
                    try:
                        current_total_daily = med["strength_mg"] * med["dose_per_intake"] * med["frequency_per_day"]
                    except Exception:
                        current_total_daily = None
                
                if current_total_daily is not None:
                    max_mg = recommended.get("max_mg")
                    min_mg = recommended.get("min_mg", 0)
                    rx_max = recommended.get("rx_max_mg")
                    
                    if max_mg is not None and current_total_daily > max_mg:
                        overall_ok = False
                        if rx_max and current_total_daily <= rx_max:
                            warnings.append(f"⚠️ {name_disp}: {current_total_daily} mg/day exceeds OTC maximum ({max_mg} mg/day) but within prescription range")
                        else:
                            errors.append(f"❌ {name_disp}: {current_total_daily} mg/day exceeds recommended maximum {max_mg} mg/day")
                    elif min_mg > 0 and current_total_daily < min_mg:
                        overall_ok = False
                        warnings.append(f"⚠️ {name_disp}: {current_total_daily} mg/day below recommended minimum {min_mg} mg/day")
                    
                    # Frequency check
                    freq = recommended.get("frequency_per_day")
                    if freq and isinstance(freq, dict):
                        curr_freq = med.get("frequency_per_day")
                        if curr_freq:
                            if curr_freq < freq["min"]:
                                warnings.append(f"⚠️ {name_disp}: Consider increasing frequency to at least {freq['min']} times per day")
                            elif curr_freq > freq["max"]:
                                warnings.append(f"⚠️ {name_disp}: Consider reducing frequency to maximum {freq['max']} times per day")
            
            # Note about monitoring
            if guidance.get("monitoring"):
                infos.append(f"🔍 {name_disp} - Monitor: {', '.join(guidance['monitoring'])}")
            
            # Side effects to watch for
            if guidance.get("side_effects"):
                infos.append(f"👁️ {name_disp} - Watch for: {', '.join(guidance['side_effects'][:3])}")

    # Display recommendations
    if meds and overall_ok and not (errors or warnings):
        st.success("✅ All medications appear appropriate for your age and condition")
    
    if errors:
        for err in errors:
            st.error(err)
    
    if warnings:
        for warn in warnings:
            st.warning(warn)
    
    if infos:
        for info in infos:
            st.info(info)

    st.divider()

    # Advanced Analysis Section
    st.markdown("## 🔍 Detailed Analysis & Recommendations")
    # Create tabs for different analyses
    tab1, tab2, tab3, tab4 = st.tabs([
        "Drug Interactions",
        "Dosage Analysis",
        "Alternatives",
        "Safety Profile"
    ])
    
    # Drug Interactions Tab
    with tab1:
        st.subheader("⚠️ Drug Interaction Analysis")
        if interaction_list:
            st.error("Potential Drug Interactions Detected")
            
            # Create a grid for interactions
            cols = st.columns(2)
            for idx, inter in enumerate(interaction_list):
                with cols[idx % 2]:
                    st.markdown(f"### {inter['drug_a']} × {inter['drug_b']}")
                    st.markdown(f"**Severity:** {inter['severity']}")
                    st.markdown(f"**Description:** {inter['description']}")
                    st.markdown("**Recommendation:** Consider alternatives or close monitoring")
                    
                    # Suggest monitoring if available
                    for drug in [inter['drug_a'], inter['drug_b']]:
                        guidance = get_age_based_dosage_guidance(drug, user_age, weight_kg)
                        if guidance and guidance.get("monitoring"):
                            st.markdown(f"**Monitor {drug}:** {', '.join(guidance['monitoring'])}")
                    st.markdown("---")
            else:
                st.success("✅ No harmful interactions detected among the current medications")
        
        # Dosage Analysis Tab
        with tab2:
            st.subheader("� Personalized Dosage Analysis")
            
            if user_age is None:
                st.warning("⚠️ Add your age in Profile for personalized dosage recommendations")
            
            if not weight_kg and user_age is not None and user_age < 12:
                st.warning("⚠️ Adding weight information would help provide more accurate pediatric dosing")
            
            # Create columns for medication cards
            cols = st.columns(2)
            
            for idx, med in enumerate(meds):
                with cols[idx % 2]:  # Alternate between columns
                    st.markdown(f"### {med.get('name_display', med.get('name'))}")
                    st.markdown("---")
                    
                    guidance = get_age_based_dosage_guidance(med.get("name"), user_age, weight_kg)
                    if not guidance:
                        st.info("No specific guidance available for this medication")
                        continue
                    
                    recommended = guidance.get("recommended")
                    if recommended and isinstance(recommended, dict):
                        current_total_daily = None
                        if med.get("strength_mg") and med.get("dose_per_intake") and med.get("frequency_per_day"):
                            current_total_daily = med["strength_mg"] * med["dose_per_intake"] * med["frequency_per_day"]
                        
                        # Display current vs recommended
                        col1, col2 = st.columns(2)
                        with col1:
                            st.write("**Current Daily Dosage:**")
                            if current_total_daily:
                                st.write(f"- Total: {current_total_daily} mg/day")
                                st.write(f"- Per dose: {med['strength_mg']} mg")
                                st.write(f"- Frequency: {med['frequency_per_day']}x daily")
                            else:
                                st.write("Incomplete dosage information")
                        
                        with col2:
                            st.write("**Recommended Range:**")
                            if recommended.get("max_mg"):
                                st.write(f"- Maximum: {recommended['max_mg']} mg/day")
                            if recommended.get("min_mg"):
                                st.write(f"- Minimum: {recommended['min_mg']} mg/day")
                            if recommended.get("frequency_per_day"):
                                st.write(f"- Frequency: {recommended['frequency_per_day']['min']}-{recommended['frequency_per_day']['max']}x daily")
                        
                        if guidance.get("note"):
                            st.info(f"**Note:** {guidance['note']}")
        
        # Alternatives Tab
        with tab3:
            st.subheader("🔄 Alternative Medications")
            
            if not meds:
                st.info("Upload a prescription to see alternative medication options")
            else:
                # Create columns for alternatives
                cols = st.columns(2)
                
                for idx, med in enumerate(meds):
                    name_disp = med.get("name_display", med.get("name"))
                    alts = suggest_alternatives(med.get("name"))
                    guidance = get_age_based_dosage_guidance(med.get("name"), user_age, weight_kg)
                    
                    if not alts:
                        continue
                    
                    with cols[idx % 2]:
                        st.markdown(f"### {name_disp}")
                        st.markdown("---")
                        
                        st.markdown("**🔄 Available alternatives:**")
                        for alt in alts:
                            st.markdown(f"- {get_display_name(alt)}")
                        
                        if guidance and guidance.get("side_effects"):
                            st.markdown("\n**⚠️ Current medication side effects:**")
                            for effect in guidance["side_effects"]:
                                st.markdown(f"- {effect}")
                        st.markdown("---")
        
        # Safety Profile Tab
        with tab4:
            st.subheader("🛡️ Safety Profile & Monitoring")
            
            if not meds:
                st.info("Upload a prescription to view safety profiles")
            else:
                # Create columns for safety profiles
                cols = st.columns(2)
                
                for idx, med in enumerate(meds):
                    name_disp = med.get("name_display", med.get("name"))
                    guidance = get_age_based_dosage_guidance(med.get("name"), user_age, weight_kg)
                    
                    if not guidance:
                        continue
                    
                    with cols[idx % 2]:
                        st.markdown(f"### {name_disp}")
                        st.markdown("---")
                        
                        # Contraindications
                        if guidance.get("contraindications"):
                            st.markdown("**⚠️ Contraindications:**")
                            for contra in guidance["contraindications"]:
                                st.markdown(f"- {contra}")
                            st.markdown("")
                        
                        # Side Effects
                        if guidance.get("side_effects"):
                            st.markdown("**👁️ Potential Side Effects:**")
                            for effect in guidance["side_effects"]:
                                st.markdown(f"- {effect}")
                            st.markdown("")
                        
                        # Monitoring Requirements
                        if guidance.get("monitoring"):
                            st.markdown("**🔍 Monitoring Required:**")
                            for monitor in guidance["monitoring"]:
                                st.markdown(f"- {monitor}")
                        st.markdown("---")

