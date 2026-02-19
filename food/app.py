import io, torch, streamlit as st
from PIL import Image
from transformers import Qwen2VLForConditionalGeneration, AutoProcessor
from qwen_vl_utils import process_vision_info

MODEL_ID = "Qwen/Qwen2-VL-2B-Instruct"

@st.cache_resource(show_spinner=False)
def load_model():
    proc = AutoProcessor.from_pretrained(MODEL_ID)
    model = Qwen2VLForConditionalGeneration.from_pretrained(
        MODEL_ID, torch_dtype="auto", device_map="auto"
    )
    return proc, model

def resize_for_model(img: Image.Image, max_size=1024):
    """Resize image while maintaining aspect ratio"""
    w, h = img.size
    if max(w, h) <= max_size:
        return img
    
    if w > h:
        new_w = max_size
        new_h = int(h * max_size / w)
    else:
        new_h = max_size
        new_w = int(w * max_size / h)
    
    return img.resize((new_w, new_h), Image.Resampling.LANCZOS)

st.set_page_config(
    page_title="Food Recognition AI", 
    page_icon="🍽️", 
    layout="centered"
)

st.title("🍽️ Food Recognition AI")
st.markdown("Upload a food image to get detailed dish identification and description")

# File uploader
img_file = st.file_uploader(
    "Choose a food image...", 
    type=["jpg", "jpeg", "png", "webp"],
    help="Supported formats: JPG, PNG, WebP"
)

# Show original image preview when uploaded
if img_file is not None:
    # Display original image as preview
    original_img = Image.open(io.BytesIO(img_file.read()))
    st.image(original_img, caption="Uploaded Image", use_column_width=True)
    
    # Analyze button
    if st.button("🔍 Analyze Food", type="primary", use_container_width=True):
        with st.spinner("Analyzing your food image..."):
            try:
                # Convert and resize for model processing
                img_rgb = original_img.convert("RGB")
                processed_img = resize_for_model(img_rgb)
                
                # Load model
                proc, model = load_model()
                
                # Enhanced system prompt for better accuracy
                system_prompt = """You are an expert food recognition AI with extensive knowledge of global cuisines. 
                
Your task is to analyze food images with maximum accuracy and provide detailed information.

ANALYSIS REQUIREMENTS:
1. Identify the specific dish name with high precision
2. Include cuisine type/origin when identifiable  
3. Provide accurate, detailed description
4. Focus on visible elements only
5. Use proper culinary terminology

OUTPUT FORMAT (be precise and clear):

**Dish:** [Specific dish name with cuisine if clear, e.g., "South Indian Idli with Sambar"]

**Description:** [Detailed description of what you see - ingredients, presentation, accompaniments, colors, textures]

GUIDELINES:
- Be highly specific with dish names
- Include regional variations when applicable
- Describe all visible components
- Mention cooking methods if apparent from appearance
- Note plating style and accompaniments
- Avoid guessing ingredients not clearly visible
- Provide culturally accurate names and descriptions"""

                messages = [{
                    "role": "user", 
                    "content": [
                        {"type": "image", "image": processed_img},
                        {"type": "text", "text": system_prompt}
                    ]
                }]
                
                # Process with chat template
                text = proc.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
                image_inputs, video_inputs = process_vision_info(messages)
                
                inputs = proc(
                    text=[text],
                    images=image_inputs, 
                    videos=video_inputs,
                    padding=True,
                    return_tensors="pt"
                ).to(model.device)
                
                # Generate response
                with torch.inference_mode(), torch.autocast("cuda", enabled=torch.cuda.is_available()):
                    out_ids = model.generate(
                        **inputs, 
                        max_new_tokens=200,
                        temperature=0.3,
                        do_sample=True,
                        top_p=0.9
                    )
                
                # Decode response
                trimmed = [o[len(i):] for i, o in zip(inputs.input_ids, out_ids)]
                response = proc.batch_decode(trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False)[0]
                
                # Display results
                st.markdown("---")
                st.subheader("🎯 Analysis Results")
                
                # Clean and format the response
                if response.strip():
                    st.markdown(response)
                else:
                    st.error("Unable to analyze the image. Please try with a clearer food image.")
                    
            except Exception as e:
                st.error(f"⚠️ Analysis failed: {str(e)}")
                st.info("💡 Please try with a different image or check your connection.")

else:
    st.markdown("""
    <div style="text-align: center; padding: 40px; color: #666;">
        <h3>🍴 Ready to identify your food?</h3>
        <p>Upload an image above to get started!</p>
    </div>
    """, unsafe_allow_html=True)

# Footer
st.markdown("---")
st.caption("🤖 Powered by Qwen2-VL-2B | Optimized for global food recognition")