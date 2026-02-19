import io, torch, streamlit as st
from PIL import Image, ImageStat
from transformers import AutoProcessor, AutoModelForCausalLM, GenerationConfig

MODEL_ID = "allenai/Molmo-7B-D-0924"

# ---------- Helpers ----------
@st.cache_resource(show_spinner=False)
def load_molmo():

    processor = AutoProcessor.from_pretrained(
        MODEL_ID, trust_remote_code=True, torch_dtype="auto", device_map="auto"
    )
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_ID, trust_remote_code=True, torch_dtype="auto", device_map="auto"
    )
    return processor, model

def ensure_rgb(img: Image.Image) -> Image.Image:
    """Molmo expects RGB. Convert RGBA/LA/etc. to RGB with a sensible background."""
    if img.mode == "RGBA":
        gray = img.convert("L")
        avg = ImageStat.Stat(gray).mean[0]
        bg = (0, 0, 0) if avg > 127 else (255, 255, 255)
        canvas = Image.new("RGB", img.size, bg)
        canvas.paste(img, (0, 0), img)
        return canvas
    if img.mode not in ("RGB",):
        return img.convert("RGB")
    return img

def build_prompt(extra_hint: str = "") -> str:
    """
    A concise, food-focused prompt. We keep it short to reduce tokens/latency,
    and ask for structured bullet points so it reads cleanly in the UI.
    """
    return f"""You are a culinary vision expert. Analyze the photo and reply in this format:

Dish: <best guess of dish name; include cuisine if clear; else say "uncertain">
One-liner: <very short catchy line about look/shine/texture/taste vibe>
Appearance: <brief: color, plating, garnish, any shine or gloss>
Texture: <brief: crispy/creamy/chewy/flaky etc; justify from visible cues>
Confidence: <0-100% for the dish guess>

Rules:
- If unsure of the exact dish, give top 2-3 candidates (comma-separated) in 'Dish' and lower confidence.
- Do not invent ingredients you cannot see.
- Keep it concise.

{extra_hint.strip()}
"""

# ---------- UI ----------
st.set_page_config(page_title="Food Image → Dish & Description (Molmo)", page_icon="🍽️", layout="centered")
st.title("🍽️ Food Image → Dish & Description (Molmo)")
st.caption("Upload any cuisine photo; the model will guess the dish and describe it briefly.")

with st.expander("⚙️ Inference Settings", expanded=False):
    max_new_tokens = st.slider("Max new tokens", 64, 512, 200, step=8)
    temperature = st.slider("Temperature", 0.0, 1.2, 0.2, step=0.05)
    add_hint = st.text_input(
        "Optional extra hint to model (e.g., 'This photo was taken in a Japanese restaurant.')",
        value=""
    )

uploaded = st.file_uploader("Upload a food image (JPG/PNG/WebP)", type=["jpg", "jpeg", "png", "webp"])
analyze = st.button("Analyze Image", type="primary", use_container_width=True)

# ---------- Inference ----------
if analyze:
    if uploaded is None:
        st.warning("Please upload an image first.")
        st.stop()

    try:
        # Load image
        img_bytes = uploaded.read()
        img = Image.open(io.BytesIO(img_bytes))
        img = ensure_rgb(img)

        st.image(img, caption="Uploaded image", use_container_width=True)

        with st.spinner("Loading Molmo & analyzing..."):
            processor, model = load_molmo()

            prompt = build_prompt(add_hint)
            # Build inputs per Molmo's processor API
            inputs = processor.process(images=[img], text=prompt)
            # Move tensors to the model's device, and add batch dim
            inputs = {k: v.to(model.device).unsqueeze(0) for k, v in inputs.items()}

            gen_cfg = GenerationConfig(
                max_new_tokens=max_new_tokens,
                temperature=temperature,
                stop_strings="<|endoftext|>",  # per Molmo quick-start
            )

            # Autocast to bf16 on GPU for speed/memory (falls back off on CPU)
            use_cuda = torch.cuda.is_available()
            with torch.autocast(device_type="cuda", dtype=torch.bfloat16, enabled=use_cuda):
                output = model.generate_from_batch(
                    inputs,
                    gen_cfg,
                    tokenizer=processor.tokenizer,
                )

            # Decode only new tokens
            new_tokens = output[0, inputs["input_ids"].size(1):]
            text = processor.tokenizer.decode(new_tokens, skip_special_tokens=True)

        st.subheader("Result")
        st.markdown(text)

        st.caption("Model: allenai/Molmo-7B-D-0924 · Inference via Transformers (processor.process → generate_from_batch).")

    except RuntimeError as e:
        if "out of memory" in str(e).lower():
            st.error(
                "CUDA out of memory. Try lowering `Max new tokens`, close other GPU apps, or run on a bigger GPU. "
                "You can also try CPU (slow) or a 4-bit quantized community build."
            )
        else:
            st.exception(e)
    except Exception as e:
        st.exception(e)

# Footer links
st.markdown(
    """
    ---
    **Resources:**  
    • Molmo 7B-D model card & quick start (Hugging Face)  
    • Molmo repo / blog for background  
    • Streamlit file uploader docs  
    """,
)
