import io, torch, streamlit as st
from PIL import Image
from transformers import AutoProcessor, AutoModelForImageTextToText

MODEL_ID = "OpenGVLab/InternVL3_5-8B-HF"  # HF-format InternVL3.5 8B

@st.cache_resource(show_spinner=False)
def load_model_cpu():
    # Load processor
    processor = AutoProcessor.from_pretrained(MODEL_ID)
    # Load model on CPU; float32 is safest on CPU
    model = AutoModelForImageTextToText.from_pretrained(
        MODEL_ID, dtype=torch.float32, device_map=None
    )
    model.to("cpu").eval()
    return processor, model

def resize_longest(img: Image.Image, longest=512):
    w, h = img.size
    s = max(w, h)
    if s <= longest: return img
    scale = longest / float(s)
    return img.resize((int(w*scale), int(h*scale)), Image.LANCZOS)

st.set_page_config(page_title="InternVL3.5-8B · CPU", page_icon="🍽️", layout="centered")
st.title("🍽️ Food photo → dish + one-liner (InternVL3.5-8B · CPU)")
st.caption("CPU-only demo (slower). Uses HF chat template to align image tokens.")

with st.expander("⚙️ Settings", expanded=False):
    max_new_tokens = st.slider("Max new tokens", 16, 128, 64, 8)
    temperature    = st.slider("Temperature", 0.0, 1.0, 0.3, 0.05)
    longest_side   = st.slider("Resize longest side (px)", 256, 768, 512, 32)
    extra_hint     = st.text_input("Optional hint (e.g., 'Taken in an Italian restaurant')", "")

img_file = st.file_uploader("Upload image (JPG/PNG/WebP)", type=["jpg","jpeg","png","webp"])
go = st.button("Analyze", type="primary")

if go:
    if not img_file:
        st.warning("Please upload an image first."); st.stop()

    img = Image.open(io.BytesIO(img_file.read())).convert("RGB")
    img = resize_longest(img, longest_side)
    st.image(img, caption=f"Preprocessed ({img.size[0]}×{img.size[1]})", width="stretch")

    processor, model = load_model_cpu()

    instruction = (
        "You are a culinary vision expert. Reply in this format:\n\n"
        "Dish: <best guess; add cuisine if clear; else 'uncertain'>\n"
        "One-liner: <very short line on look/shine/texture>\n"
        "Appearance: <brief: color/plating/garnish/any gloss>\n"
        "Texture: <brief: crispy/creamy/chewy/flaky; justify from visible cues>\n"
        "Confidence: <0-100%>\n"
        "Rules: don't invent ingredients you cannot see; if unsure, list top 2–3 candidates."
    )
    if extra_hint.strip():
        instruction += f"\n\nContext: {extra_hint.strip()}"

    messages = [{
        "role": "user",
        "content": [
            {"type": "image", "image": img},
            {"type": "text",  "text": instruction},
        ],
    }]

    # Build inputs with the chat template (ensures image placeholders match features)
    inputs = processor.apply_chat_template(
        messages,
        add_generation_prompt=True,
        tokenize=True,
        return_tensors="pt",
        return_dict=True,
    )

    # Force CPU tensors
    inputs = {k: (v.to("cpu") if isinstance(v, torch.Tensor) else v) for k, v in inputs.items()}

    with torch.inference_mode():  # CPU: no autocast
        out_ids = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=True,         # so temperature/top_p matter
            temperature=temperature,
            top_p=0.9
        )

    # Decode only the generated continuation (skip prompt tokens)
    gen_only = out_ids[0, inputs["input_ids"].shape[1]:]
    text_out = processor.decode(gen_only, skip_special_tokens=True)

    st.subheader("Result")
    st.markdown(text_out)

st.caption("Follows HF InternVL docs: AutoProcessor + AutoModelForImageTextToText + chat template → generate.")
