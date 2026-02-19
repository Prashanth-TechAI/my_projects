import os
import logging
import pandas as pd
import tensorflow as tf
from tensorflow.keras import layers, models, callbacks
from sklearn.preprocessing import LabelEncoder
import pickle

# ─── 1. CONFIGURATION ──────────────────────────────────────────────────────────
DATA_PATH = "dataset.csv"  # Path to your CSV with two columns: query,intent
MODELS_DIR = "models"
INTENT_DIR = os.path.join(MODELS_DIR, "intent_classifier")
LABEL_ENCODER_PATH = os.path.join(MODELS_DIR, "label_encoder.pkl")
VOCAB_PATH = os.path.join(MODELS_DIR, "vocab.pkl")

# Hyperparameters
MAX_TOKENS = 10000       # Vocabulary size
SEQ_LEN = 50             # Max tokens per query
EMBED_DIM = 128          # Embedding dimensionality
LSTM_UNITS = 64          # Bi-LSTM hidden size
DENSE_UNITS = [128, 64]  # Dense layers
BATCH_SIZE = 32
EPOCHS = 50
LR_PATIENCE = 3         # Reduce LR on plateau patience
LOG_LEVEL = logging.INFO

# Ensure directories exist
os.makedirs(INTENT_DIR, exist_ok=True)
os.makedirs(MODELS_DIR, exist_ok=True)

# Logging
logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s [%(levelname)s] %(message)s")

# ─── 2. LOAD & CLEAN DATA ─────────────────────────────────────────────────────
logging.info("Loading dataset from %s", DATA_PATH)
df = pd.read_csv(DATA_PATH, header=None, names=["query", "intent"]).dropna()
df['intent'] = df['intent'].str.strip().str.replace('"', '').str.replace("'", "")

# ─── 3. LABEL ENCODING ─────────────────────────────────────────────────────────
logging.info("Encoding intent labels")
le = LabelEncoder()
labels = le.fit_transform(df['intent'].values)
with open(LABEL_ENCODER_PATH, 'wb') as f:
    pickle.dump(le, f)
num_classes = len(le.classes_)

# ─── 4. TEXT VECTORIZATION ────────────────────────────────────────────────────
logging.info("Building TextVectorization layer and adapting vocabulary")
vectorizer = layers.TextVectorization(
    max_tokens=MAX_TOKENS,
    output_mode='int',
    output_sequence_length=SEQ_LEN,
    name='text_vectorization'
)
vectorizer.adapt(df['query'].values)

# Save vocabulary
with open(VOCAB_PATH, 'wb') as f:
    pickle.dump(vectorizer.get_vocabulary(), f)

# ─── 5. MODEL ARCHITECTURE ─────────────────────────────────────────────────────
logging.info("Building the model architecture")
inputs = tf.keras.Input(shape=(), dtype=tf.string, name='query')
x = vectorizer(inputs)
x = layers.Embedding(input_dim=MAX_TOKENS + 1, output_dim=EMBED_DIM)(x)
x = layers.Bidirectional(layers.LSTM(LSTM_UNITS))(x)
for units in DENSE_UNITS:
    x = layers.Dense(units, activation='relu')(x)
    x = layers.BatchNormalization()(x)
    x = layers.Dropout(0.3)(x)
outputs = layers.Dense(num_classes, activation='softmax', name='intent')(x)

model = models.Model(inputs, outputs, name='intent_classifier')
model.compile(
    optimizer='adam',
    loss='sparse_categorical_crossentropy',
    metrics=['accuracy']
)
model.summary()

# ─── 6. PREPARE DATASET ────────────────────────────────────────────────────────
logging.info("Preparing tf.data dataset")
dataset = tf.data.Dataset.from_tensor_slices((df['query'].values, labels))
dataset = dataset.shuffle(buffer_size=len(df)).batch(BATCH_SIZE).prefetch(tf.data.AUTOTUNE)

# ─── 7. CALLBACKS ──────────────────────────────────────────────────────────────
checkpoint_cb = callbacks.ModelCheckpoint(
    filepath=INTENT_DIR,
    monitor='accuracy',
    save_best_only=True,
    save_format='tf',
    verbose=1
)
reduce_lr_cb = callbacks.ReduceLROnPlateau(
    monitor='loss',
    factor=0.5,
    patience=LR_PATIENCE,
    verbose=1
)

# ─── 8. TRAIN ─────────────────────────────────────────────────────────────────
logging.info("Starting training for %d epochs", EPOCHS)
history = model.fit(
    dataset,
    epochs=EPOCHS,
    callbacks=[checkpoint_cb, reduce_lr_cb]
)

# ─── 9. FINAL SAVE ────────────────────────────────────────────────────────────
logging.info("Loading best model and exporting to SavedModel format")
best = tf.keras.models.load_model(INTENT_DIR)
best.save(INTENT_DIR, save_format='tf')
logging.info("Training complete. SavedModel available at %s", INTENT_DIR)