import os
import io
import time
import requests
import streamlit as st
from PIL import Image
import pandas as pd

API_URL = os.getenv("MA_API_URL", "http://127.0.0.1:8000/menu-analysis-api")

st.set_page_config(
    page_title="Menu Analysis System", 
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Updated oil health risk mapping with better classifications
oil_health_info = {
    "trans_fats": "very_high_risk",
    "palm_oil": "high_risk", 
    "coconut_oil": "safe",  # Changed from medium_risk - good saturated fat source
    "sunflower_oil": "medium_risk",  # Refined oils have processing concerns
    "soybean_oil": "high_risk",  # High omega-6, heavily processed
    "canola_oil": "medium_risk",  # Processed but better omega profile
    "olive_oil": "safe",
    "extra_virgin_olive_oil": "safe",
    "avocado_oil": "safe",
    "ghee": "safe",  # Changed from medium_risk - traditional, unprocessed
    "butter": "safe",  # Changed from medium_risk - natural, unprocessed
    "mustard_oil": "safe",  # Traditional oil with good properties
    "sesame_oil": "safe",  # Traditional, stable oil
    "peanut_oil": "medium_risk",
    "vegetable_oil": "high_risk",  # Usually refined seed oils
    "corn_oil": "high_risk",  # High omega-6, processed
    "safflower_oil": "medium_risk",
    "rice_bran_oil": "low_risk",  # Better than most seed oils
    "no_oil_required": "safe"
}

risk_labels = {
    "very_high_risk": "Very High Risk",
    "high_risk": "High Risk", 
    "medium_risk": "Medium Risk",
    "low_risk": "Low Risk",
    "safe": "Safe"
}

# Risk level scoring for weighted assessment
risk_scores = {
    "very_high_risk": 4,
    "high_risk": 3,
    "medium_risk": 2,
    "low_risk": 1,
    "safe": 0
}

def get_risk_level(oil_name):
    """Get risk level for an oil with better matching"""
    clean_oil = oil_name.lower().replace('_', ' ').strip()
    
    # Direct matches first
    if clean_oil in oil_health_info:
        return oil_health_info[clean_oil]
    
    # Partial matches with priority for specific oils
    for oil_key, risk in oil_health_info.items():
        oil_key_clean = oil_key.replace('_', ' ')
        if oil_key_clean in clean_oil or clean_oil in oil_key_clean:
            return risk
    
    # Default for unknown oils - assume medium risk
    return "medium_risk"

def calculate_weighted_risk(predicted_oils):
    """
    Calculate weighted risk based on oil probabilities and their individual risks
    Good oils with high probability should make dish safer
    """
    if not predicted_oils:
        return "safe"
    
    total_weighted_score = 0
    total_weight = 0
    safe_oil_weight = 0
    
    for oil, probability in predicted_oils.items():
        risk_level = get_risk_level(oil)
        risk_score = risk_scores[risk_level]
        
        # Weight by probability
        weighted_score = risk_score * probability
        total_weighted_score += weighted_score
        total_weight += probability
        
        # Track safe oils contribution
        if risk_level == "safe":
            safe_oil_weight += probability
    
    if total_weight == 0:
        return "safe"
    
    # Calculate average weighted risk
    average_risk_score = total_weighted_score / total_weight
    
    # If safe oils dominate (>60% probability), dish is safe
    if safe_oil_weight > 0.5:
        return "safe"
    
    # Convert back to risk level

    elif average_risk_score >= 2.5:
        return "high_risk"
    elif average_risk_score >= 1.5:
        return "medium_risk"
    elif average_risk_score >= 0.5:
        return "low_risk"
    else:
        return "safe"

st.markdown("""
<style>
.stApp {
    background-color: #ffffff;
}

.main-header {
    background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
    color: white;
    padding: 2rem;
    border-radius: 12px;
    text-align: center;
    margin-bottom: 2rem;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
}

.main-header h1 {
    font-size: 2.5rem;
    margin-bottom: 0.5rem;
    font-weight: 700;
}

.main-header p {
    font-size: 1.1rem;
    margin: 0;
    opacity: 0.9;
}

.upload-section {
    background: #f8f9fa;
    border: 2px dashed #dee2e6;
    border-radius: 12px;
    padding: 2rem;
    text-align: center;
    margin: 1rem 0;
    transition: border-color 0.3s;
}

.upload-section:hover {
    border-color: #667eea;
}

.section-card {
    background: #ffffff;
    border: 1px solid #e9ecef;
    border-radius: 12px;
    padding: 1.5rem;
    margin: 1rem 0;
    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
}

.section-title {
    color: #343a40;
    font-size: 1.4rem;
    font-weight: 600;
    margin-bottom: 1rem;
    border-bottom: 3px solid #667eea;
    padding-bottom: 0.5rem;
    display: inline-block;
}

.file-info {
    background: #e3f2fd;
    border: 1px solid #bbdefb;
    border-radius: 8px;
    padding: 1rem;
    margin: 1rem 0;
    font-size: 0.9rem;
    color: #1565c0;
}

.stButton > button {
    background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
    color: white;
    border: none;
    border-radius: 8px;
    padding: 0.75rem 2rem;
    font-weight: 600;
    width: 100%;
    transition: all 0.3s;
}

.stButton > button:hover {
    transform: translateY(-2px);
    box-shadow: 0 4px 8px rgba(102, 126, 234, 0.3);
}

.restaurant-info {
    background: linear-gradient(135deg, #667eea, #764ba2);
    color: white;
    padding: 1rem;
    border-radius: 8px;
    text-align: center;
    margin: 1rem 0;
}

.risk-legend {
    background: #f8f9fa;
    border-radius: 8px;
    padding: 1rem;
    margin: 1rem 0;
    border-left: 4px solid #667eea;
}

.risk-legend h4 {
    margin-bottom: 0.5rem;
    color: #343a40;
}
</style>
""", unsafe_allow_html=True)

# Main header
st.markdown("""
<div class="main-header">
    <h1>Menu Analysis System</h1>
    <p>Expert-level analysis of restaurant menus with intelligent oil health risk assessment</p>
</div>
""", unsafe_allow_html=True)

# Initialize session state
if 'uploaded_file' not in st.session_state:
    st.session_state.uploaded_file = None
if 'analysis_results' not in st.session_state:
    st.session_state.analysis_results = None
if 'processing_time' not in st.session_state:
    st.session_state.processing_time = None

col1, col2 = st.columns([1, 1], gap="large")

with col1:
    st.markdown("""
    <div class="section-card">
        <div class="section-title">Upload Menu Image</div>
        <div class="upload-section">
            <h4 style="color: #343a40; margin-bottom: 0.5rem;">Select Restaurant Menu</h4>
            <p style="color: #6c757d; margin: 0;">Upload a clear image of the restaurant menu for comprehensive analysis</p>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    uploaded = st.file_uploader(
        "Choose menu image file",
        type=["png", "jpg", "jpeg", "tif", "tiff", "bmp"],
        label_visibility="collapsed"
    )

    # Update session state when new file is uploaded
    if uploaded != st.session_state.uploaded_file:
        st.session_state.uploaded_file = uploaded
        st.session_state.analysis_results = None
        st.session_state.processing_time = None

    if uploaded:
        st.markdown('<div class="section-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">Image Preview</div>', unsafe_allow_html=True)
        
        preview_img = Image.open(uploaded).convert("RGB")
        st.image(preview_img, use_container_width=True)
        
        file_size = len(uploaded.getvalue()) / (1024 * 1024)
        width, height = preview_img.size
        
        st.markdown(f"""
        <div class="file-info">
            <strong>File:</strong> {uploaded.name}<br>
            <strong>Size:</strong> {file_size:.2f} MB<br>
            <strong>Dimensions:</strong> {width} x {height} pixels<br>
            <strong>Type:</strong> {uploaded.type}
        </div>
        """, unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

with col2:
    st.markdown("""
    <div class="section-card">
        <div class="section-title">Analysis Control</div>
    """, unsafe_allow_html=True)
    
    analyze_btn = st.button("Analyze Menu", type="primary", disabled=not uploaded)
    
    st.markdown('</div>', unsafe_allow_html=True)

    # Oil Risk Legend
    st.markdown("""
    <div class="risk-legend">
        <h4>Oil Health Risk Assessment</h4>
        <p><strong>Safe:</strong> Traditional oils (butter, ghee, olive oil, coconut oil)</p>
        <p><strong>Low-Medium Risk:</strong> Some processing but acceptable</p>
        <p><strong>High Risk:</strong> Heavily processed seed oils (soybean, corn, vegetable oil)</p>
        <p><em>Assessment considers oil probability weightings and traditional vs. processed nature</em></p>
    </div>
    """, unsafe_allow_html=True)

    if analyze_btn and uploaded:
        try:
            start_time = time.time()
            
            # Prepare image for API
            img = Image.open(uploaded).convert("RGB")
            buf = io.BytesIO()
            fmt = "PNG"
            mime = uploaded.type or "image/png"
            
            if mime.lower() in ("image/jpeg", "image/jpg") or uploaded.name.lower().endswith((".jpg", ".jpeg")):
                fmt, mime = "JPEG", "image/jpeg"
            
            img.save(buf, format=fmt, quality=95)
            buf.seek(0)

            files = {"file": (uploaded.name, buf, mime)}
            
            with st.spinner("Analyzing menu..."):
                resp = requests.post(API_URL, files=files, timeout=60)
            
            processing_time = time.time() - start_time
            st.session_state.processing_time = processing_time

            if resp.status_code != 200:
                try:
                    detail = resp.json().get("detail", "Unknown error")
                except Exception:
                    detail = resp.text
                
                st.error(f"Analysis Failed: {detail}")
            else:
                data = resp.json()
                st.session_state.analysis_results = data
                st.success(f"Analysis completed in {processing_time:.2f} seconds")

        except requests.Timeout:
            st.error("Request timeout. Please try again with a smaller image.")
        except requests.ConnectionError:
            st.error("Cannot connect to analysis service. Please check if the service is running.")
        except Exception as e:
            st.error(f"Analysis error: {str(e)}")

    # Display Results
    if st.session_state.analysis_results:
        data = st.session_state.analysis_results
        processing_time = st.session_state.processing_time or 0
        
        # Restaurant info - FIXED
        restaurant_type = (data.get("restaurant_type") or "Unknown").replace('_', ' ').title()
        sections = data.get("sections", [])
        total_items = sum(len(section.get("items", [])) for section in sections)
        
        st.markdown(f"""
        <div class="restaurant-info">
            <h3>{restaurant_type}</h3>
            <p>Processing: {processing_time:.1f}s | Sections: {len(sections)} | Items: {total_items}</p>
        </div>
        """, unsafe_allow_html=True)
        
        # Collect all items
        all_items = []
        safe_count = 0
        
        for section in sections:
            section_title = section.get("title", "")
            items = section.get("items", [])
            for item in items:
                dish_name = item.get("dish", "Unknown")
                description = item.get("description") or "No description"
                # FIXED - Safe handling of None values
                cooking_method = (item.get("cookingmethod") or "Unknown").replace('_', ' ').title()
                cuisine_type = (item.get("cuisinetype") or "Unknown").replace('_', ' ').title()
                oil_analysis = item.get("oil_analysis", {})
                
                # Get top oils and calculate weighted risk
                top_oils = []
                overall_risk = "safe"
                
                if oil_analysis and 'predicted_oils' in oil_analysis:
                    predicted_oils = oil_analysis['predicted_oils']
                    
                    # Use weighted risk calculation
                    overall_risk = calculate_weighted_risk(predicted_oils)
                    
                    # Get top 3 oils for display
                    sorted_oils = sorted(predicted_oils.items(), key=lambda x: x[1], reverse=True)[:3]
                    
                    for oil, prob in sorted_oils:
                        oil_display = oil.replace('_', ' ').title()
                        risk = get_risk_level(oil)
                        risk_indicator = "✓" if risk == "safe" else "⚠" if risk in ["low_risk", "medium_risk"] else "⚡"
                        top_oils.append(f"{risk_indicator} {oil_display} ({prob:.1%})")
                
                if overall_risk == "safe":
                    safe_count += 1
                
                all_items.append({
                    'Section': section_title,
                    'Dish Name': dish_name,
                    'Description': description if description != "No description" else "",
                    'Cooking Method': cooking_method,
                    'Cuisine Type': cuisine_type,
                    'Top Oils (Risk-Weighted)': " | ".join(top_oils) if top_oils else "No oils required ✓",
                    'Overall Risk': risk_labels.get(overall_risk, "Unknown")
                })
        
        if all_items:
            df = pd.DataFrame(all_items)
            
            # Show summary statistics
            total_dishes = len(all_items)
            safe_percentage = (safe_count / total_dishes) * 100 if total_dishes > 0 else 0
            
            st.markdown(f"""
            <div style="background: #e8f5e8; padding: 1rem; border-radius: 8px; margin: 1rem 0; border-left: 4px solid #4caf50;">
                <h4 style="color: #2e7d32; margin: 0;">Menu Health Summary</h4>
                <p style="margin: 0.5rem 0 0 0; color: #1b5e20;">
                    <strong>{safe_count}</strong> out of <strong>{total_dishes}</strong> dishes are classified as <strong>Safe</strong> 
                    ({safe_percentage:.1f}%) based on weighted oil analysis
                </p>
            </div>
            """, unsafe_allow_html=True)
            
            # Enhanced color coding for risk levels
            def color_risk(val):
                if val == "Very High Risk":
                    return 'background-color: #ffcdd2; color: #c62828; font-weight: bold;'
                elif val == "High Risk":
                    return 'background-color: #ffab91; color: #d84315; font-weight: bold;'
                elif val == "Medium Risk": 
                    return 'background-color: #fff3c4; color: #ef6c00; font-weight: bold;'
                elif val == "Low Risk":
                    return 'background-color: #e1f5fe; color: #0277bd; font-weight: bold;'
                elif val == "Safe":
                    return 'background-color: #c8e6c9; color: #2e7d32; font-weight: bold;'
                return ''
            
            # Style the entire dataframe
            styled_df = df.style.applymap(color_risk, subset=['Overall Risk']).set_table_styles([
                {
                    'selector': 'th',
                    'props': [
                        ('background-color', '#667eea'),
                        ('color', 'white'),
                        ('font-weight', 'bold'),
                        ('text-align', 'center'),
                        ('padding', '12px'),
                        ('border', '1px solid #ddd')
                    ]
                },
                {
                    'selector': 'td',
                    'props': [
                        ('text-align', 'left'),
                        ('padding', '10px'),
                        ('border', '1px solid #ddd'),
                        ('font-size', '14px')
                    ]
                },
                {
                    'selector': 'table',
                    'props': [
                        ('border-collapse', 'collapse'),
                        ('margin', '25px 0'),
                        ('font-size', '0.9em'),
                        ('border-radius', '8px'),
                        ('overflow', 'hidden'),
                        ('box-shadow', '0 0 20px rgba(0, 0, 0, 0.15)')
                    ]
                }
            ])
            
            st.markdown("### Expert Menu Analysis Results")
            st.dataframe(styled_df, use_container_width=True, height=450)
        else:
            st.warning("No menu items detected. Please try uploading a clearer image.")
    
    elif not uploaded:
        st.info("Upload a restaurant menu image to get started with expert analysis")

# Footer
st.markdown("<br><hr>", unsafe_allow_html=True)
st.markdown("""
<div style="text-align: center; padding: 1rem; color: #6c757d; font-size: 0.9rem;">
    Menu Analysis System | Probability-Based Seed Oil Detection & Health Protection
</div>
""", unsafe_allow_html=True)