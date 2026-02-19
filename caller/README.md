# Antigravity Voice Agent

A real-time Web-Based Voice AI Agent that allows you to talk to an AI via your browser microphone, receiving audio replies instantly.

## Architecture

- **Frontend**: React (Vite) + Tailwind CSS
- **Backend**: Python FastAPI + WebSockets
- **AI Pipeline**:
  - STT: Sarvam AI / Deepgram
  - LLM: OpenAI GPT-4o-mini
  - TTS: OpenAI `tts-1`

## Setup Instructions

### 1. Backend Setup

 Navigate to the backend directory:
 ```bash
 cd backend
 ```

 Create a virtual environment and activate it:
 ```bash
 python -m venv venv
 source venv/bin/activate  # On Windows: venv\Scripts\activate
 ```

 Install dependencies:
 ```bash
 pip install -r requirements.txt
 ```

 Configure API Keys:
 Copy `.env.example` to `.env` and fill in your keys:
 ```bash
 cp .env.example .env
 ```
 *Needed Keys*: `OPENAI_API_KEY`, `SARVAM_API_KEY` (optional), `DEEPGRAM_API_KEY` (optional).

 Run the server:
 ```bash
 uvicorn main:app --reload
 ```
 The server will start at `http://localhost:8000`.

### 2. Frontend Setup

 Open a new terminal and navigate to the frontend directory:
 ```bash
 cd frontend
 ```

 Install dependencies:
 ```bash
 npm install
 ```

 Run the development server:
 ```bash
 npm run dev
 ```

### 3. Usage

1. Open the frontend URL (usually `http://localhost:5173`) in your browser.
2. Click the microphone button to start talking.
3. Allow microphone permissions.
4. Speak normally. Click the button again to stop and send, or implement silence detection (future scope). The current setup sends the audio when you stop recording.
5. Listen to the AI's response!
