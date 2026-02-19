import os
import io
import time
import requests
import streamlit as st
from PIL import Image

API_URL = os.getenv("LD_API_URL", "http://localhost:8000/label-detection-api")

st.set_page_config(
    page_title="Label Detection System", 
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown("""
<style>
.stApp {
    background-color: #ffffff;
}

.main-header {
    background: #f8f9fa;
    border: 1px solid #e9ecef;
    padding: 1.5rem;
    border-radius: 8px;
    text-align: center;
    margin-bottom: 2rem;
}

.main-header h1 {
    color: #343a40;
    font-size: 2rem;
    margin-bottom: 0.5rem;
}

.main-header p {
    color: #6c757d;
    margin: 0;
}

.upload-box {
    border: 2px dashed #dee2e6;
    border-radius: 8px;
    padding: 2rem;
    text-align: center;
    background: #f8f9fa;
    margin: 1rem 0;
}

.results-container {
    background: #ffffff;
    border: 1px solid #e9ecef;
    border-radius: 8px;
    padding: 1.5rem;
    margin: 1rem 0;
}

.seed-oil-item {
    background: #fff3cd;
    border: 1px solid #ffeaa7;
    border-radius: 6px;
    padding: 0.75rem;
    margin: 0.5rem 0;
    color: #856404;
    font-weight: 500;
}

.clean-result {
    background: #d4edda;
    border: 1px solid #c3e6cb;
    border-radius: 6px;
    padding: 1rem;
    color: #155724;
    font-weight: 500;
    text-align: center;
}

.info-box {
    background: #e7f3ff;
    border: 1px solid #b3d9ff;
    border-radius: 6px;
    padding: 0.75rem;
    margin: 0.5rem 0;
    color: #004085;
}

.metric-row {
    display: flex;
    gap: 1rem;
    margin: 1rem 0;
}

.metric-item {
    background: #f8f9fa;
    border: 1px solid #e9ecef;
    border-radius: 6px;
    padding: 0.75rem;
    flex: 1;
    text-align: center;
}

.metric-value {
    font-size: 1.2rem;
    font-weight: bold;
    color: #343a40;
}

.metric-label {
    font-size: 0.85rem;
    color: #6c757d;
    margin-top: 0.25rem;
}

.stButton > button {
    background: #007bff;
    color: white;
    border: none;
    border-radius: 6px;
    padding: 0.75rem 1.5rem;
    font-weight: 500;
    width: 100%;
    transition: background-color 0.2s;
}

.stButton > button:hover {
    background: #0056b3;
}

.section-title {
    color: #343a40;
    font-size: 1.25rem;
    font-weight: 600;
    margin-bottom: 1rem;
    border-bottom: 2px solid #e9ecef;
    padding-bottom: 0.5rem;
}

.file-info {
    background: #f8f9fa;
    border: 1px solid #e9ecef;
    border-radius: 6px;
    padding: 0.5rem 1rem;
    margin: 0.5rem 0;
    font-size: 0.9rem;
    color: #6c757d;
}

.ocr-selection {
    background: #f8f9fa;
    border: 1px solid #e9ecef;
    border-radius: 6px;
    padding: 1rem;
    margin: 1rem 0;
}

.ocr-mode-info {
    background: #e3f2fd;
    border: 1px solid #bbdefb;
    border-radius: 6px;
    padding: 0.75rem;
    margin: 0.5rem 0;
    color: #0d47a1;
    font-size: 0.9rem;
}

.error-box {
    background: #f8d7da;
    border: 1px solid #f5c6cb;
    border-radius: 6px;
    padding: 1rem;
    color: #721c24;
    margin: 1rem 0;
}

.warning-box {
    background: #fff3cd;
    border: 1px solid #ffeaa7;
    border-radius: 6px;
    padding: 1rem;
    color: #856404;
    margin: 1rem 0;
}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="main-header">
    <h1>Label Detection System</h1>
    <p>Seed oil analysis for food product labels</p>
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
    st.markdown('<div class="section-title">Upload Image</div>', unsafe_allow_html=True)
    
    st.markdown("""
    <div class="upload-box">
        <h4 style="color: #343a40; margin-bottom: 0.5rem;">Select Product Label Image</h4>
        <p style="color: #6c757d; margin: 0;">Upload a clear image showing the ingredients list</p>
    </div>
    """, unsafe_allow_html=True)
    
    uploaded = st.file_uploader(
        "Choose file",
        type=["png", "jpg", "jpeg", "tif", "tiff", "bmp"],
        label_visibility="collapsed"
    )

    # Update session state when new file is uploaded
    if uploaded != st.session_state.uploaded_file:
        st.session_state.uploaded_file = uploaded
        st.session_state.analysis_results = None
        st.session_state.processing_time = None

    if uploaded:
        st.markdown('<div class="section-title">Image Preview</div>', unsafe_allow_html=True)
        
        preview_img = Image.open(uploaded).convert("RGB")
        st.image(preview_img, use_container_width=True)
        
        file_size = len(uploaded.getvalue()) / (1024 * 1024)
        st.markdown(f"""
        <div class="file-info">
            <strong>File:</strong> {uploaded.name} | <strong>Size:</strong> {file_size:.2f} MB
        </div>
        """, unsafe_allow_html=True)

with col2:
    st.markdown('<div class="section-title">OCR Configuration</div>', unsafe_allow_html=True)
    
    st.markdown("""
    <div class="ocr-selection">
        <h4 style="color: #343a40; margin-bottom: 0.5rem;">Select OCR Engine</h4>
    </div>
    """, unsafe_allow_html=True)
    
    ocr_mode = st.selectbox(
        "OCR Mode",
        options=["auto", "aws_textract", "paddleocr", "doctr"],
        format_func=lambda x: {
            "auto": "Auto (Recommended)",
            "aws_textract": "AWS Textract",
            "paddleocr": "PaddleOCR",
            "doctr": "DocTR (Local)"
        }[x],
        help="Choose the OCR engine for text extraction",
        label_visibility="collapsed"
    )
    
    # OCR Mode Information
    mode_descriptions = {
        "auto": "Automatically selects the best OCR engine: AWS Textract → PaddleOCR → DocTR fallback",
        "aws_textract": "AWS cloud-based OCR service - best for complex layouts and handwritten text",
        "paddleocr": "PaddlePaddle OCR - excellent balance of accuracy and speed for printed text",
        "doctr": "Local OCR processing - fast but may be less accurate for complex images"
    }
    
    st.markdown(f"""
    <div class="ocr-mode-info">
        <strong>Selected:</strong> {ocr_mode.upper()}<br>
        {mode_descriptions[ocr_mode]}
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("<br>", unsafe_allow_html=True)
    detect_btn = st.button("Analyze Image", type="primary", disabled=not uploaded)

    st.markdown('<div class="section-title">Analysis Results</div>', unsafe_allow_html=True)
    
    if detect_btn and uploaded:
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
            params = {"ocr_mode": ocr_mode}
            
            with st.spinner("Processing image..."):
                resp = requests.post(API_URL, files=files, params=params, timeout=45)
            
            processing_time = time.time() - start_time
            st.session_state.processing_time = processing_time

            if resp.status_code != 200:
                try:
                    detail = resp.json().get("detail", "Unknown error")
                except Exception:
                    detail = resp.text
                
                st.markdown(f"""
                <div class="error-box">
                    <strong>Analysis Failed:</strong> {detail}
                </div>
                """, unsafe_allow_html=True)
                
                if resp.status_code == 422:
                    st.markdown("""
                    <div class="warning-box">
                        <strong>Tip:</strong> Try switching to 'Auto' mode or a different OCR engine
                    </div>
                    """, unsafe_allow_html=True)
            else:
                data = resp.json()
                st.session_state.analysis_results = data
                
                # Display metrics
                ocr_mode_used = data.get("ocr_mode_used", ocr_mode)
                st.markdown(f"""
                <div class="metric-row">
                    <div class="metric-item">
                        <div class="metric-value">{processing_time:.1f}s</div>
                        <div class="metric-label">Processing Time</div>
                    </div>
                    <div class="metric-item">
                        <div class="metric-value">{ocr_mode_used.upper()}</div>
                        <div class="metric-label">OCR Engine Used</div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
                # Display results
                seed_oils = data.get("seed_oils", [])
                
                st.markdown('<div class="section-title">Detection Results</div>', unsafe_allow_html=True)
                
                if seed_oils and seed_oils != ["No seed oils present in this product."] and not any("No seed oils" in oil for oil in seed_oils):
                    st.markdown("**Seed oils found in this product:**")
                    
                    valid_oils = [oil for oil in seed_oils if "No seed oils" not in oil]
                    
                    for oil in valid_oils:
                        st.markdown(f"""
                        <div class="seed-oil-item">
                            {oil}
                        </div>
                        """, unsafe_allow_html=True)
                    
                    st.markdown(f"""
                    <div class="info-box">
                        <strong>Total detected:</strong> {len(valid_oils)} seed oil(s)
                    </div>
                    """, unsafe_allow_html=True)
                else:
                    st.markdown("""
                    <div class="clean-result">
                        No seed oils present in this product label.
                    </div>
                    """, unsafe_allow_html=True)

        except requests.Timeout:
            st.markdown("""
            <div class="error-box">
                <strong>Timeout Error:</strong> Request took too long. Please try again.
            </div>
            """, unsafe_allow_html=True)
        except requests.ConnectionError:
            st.markdown("""
            <div class="error-box">
                <strong>Connection Error:</strong> Cannot connect to analysis service. Please check if the service is running.
            </div>
            """, unsafe_allow_html=True)
        except Exception as e:
            st.markdown(f"""
            <div class="error-box">
                <strong>Analysis Error:</strong> {str(e)}
            </div>
            """, unsafe_allow_html=True)
    
    elif st.session_state.analysis_results:
        # Show previous results if available
        data = st.session_state.analysis_results
        processing_time = st.session_state.processing_time or 0
        
        ocr_mode_used = data.get("ocr_mode_used", "unknown")
        st.markdown(f"""
        <div class="metric-row">
            <div class="metric-item">
                <div class="metric-value">{processing_time:.1f}s</div>
                <div class="metric-label">Processing Time</div>
            </div>
            <div class="metric-item">
                <div class="metric-value">{ocr_mode_used.upper()}</div>
                <div class="metric-label">OCR Engine Used</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        seed_oils = data.get("seed_oils", [])
        
        st.markdown('<div class="section-title">Detection Results</div>', unsafe_allow_html=True)
        
        if seed_oils and seed_oils != ["No seed oils present in this product."] and not any("No seed oils" in oil for oil in seed_oils):
            st.markdown("**Seed oils found in this product:**")
            
            valid_oils = [oil for oil in seed_oils if "No seed oils" not in oil]
            
            for oil in valid_oils:
                st.markdown(f"""
                <div class="seed-oil-item">
                    {oil}
                </div>
                """, unsafe_allow_html=True)
            
            st.markdown(f"""
            <div class="info-box">
                <strong>Total detected:</strong> {len(valid_oils)} seed oil(s)
            </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown("""
            <div class="clean-result">
                Clean Product - No seed oils detected
            </div>
            """, unsafe_allow_html=True)
    
    else:
        st.markdown("""
        <div class="results-container">
            <div style="text-align: center; padding: 2rem; color: #6c757d;">
                <h4 style="color: #343a40;">Ready for Analysis</h4>
                <p>Upload a product label image and select OCR mode to detect seed oils</p>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        # st.markdown('<div class="section-title">System Information</div>', unsafe_allow_html=True)
        
        # st.markdown("""
        # <div class="info-box">
        #     <strong>OCR Engines:</strong> AWS Textract, DocTR, Auto-selection
        # </div>
        # """, unsafe_allow_html=True)
        
        # st.markdown("""
        # <div class="info-box">
        #     <strong>Supported Formats:</strong> PNG, JPEG, TIFF, BMP
        # </div>
        # """, unsafe_allow_html=True)
        
        # st.markdown("""
        # <div class="info-box">
        #     <strong>Maximum File Size:</strong> 12MB
        # </div>
        # """, unsafe_allow_html=True)
        
        # st.markdown("""
        # <div class="info-box">
        #     <strong>Average Processing:</strong> 3-8 seconds
        # </div>
        # """, unsafe_allow_html=True)

# st.markdown("<br><hr>", unsafe_allow_html=True)
# st.markdown("""
# <div style="text-align: center; padding: 1rem; color: #6c757d; font-size: 0.9rem;">
#     Seed Oil Detection System | Multi-Engine OCR Technology
# </div>
# """, unsafe_allow_html=True)