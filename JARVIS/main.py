from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import openai
import os
from typing import Optional
import uvicorn

app = FastAPI(title="Speech-to-Speech Chatbot")

# Configure OpenAI client
openai.api_key = os.getenv("OPENAI_API_KEY")
if not openai.api_key:
    raise ValueError("OPENAI_API_KEY environment variable is required")

client = openai.OpenAI(api_key=openai.api_key)

# Request/Response models
class ChatRequest(BaseModel):
    message: str
    conversation_history: Optional[list] = []

class ChatResponse(BaseModel):
    response: str
    status: str

# Store conversation history (in production, use a database)
conversation_store = {}

@app.get("/", response_class=HTMLResponse)
async def get_chat_interface():
    """Serve the HTML chat interface"""
    html_content = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Speech-to-Speech Chatbot</title>
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }
            
            body {
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                display: flex;
                align-items: center;
                justify-content: center;
            }
            
            .container {
                background: white;
                border-radius: 20px;
                box-shadow: 0 20px 60px rgba(0, 0, 0, 0.1);
                padding: 30px;
                max-width: 600px;
                width: 90%;
            }
            
            .header {
                text-align: center;
                margin-bottom: 30px;
            }
            
            .header h1 {
                color: #333;
                margin-bottom: 10px;
                font-size: 2.5em;
            }
            
            .header p {
                color: #666;
                font-size: 1.1em;
            }
            
            .chat-container {
                border: 2px solid #e0e0e0;
                border-radius: 15px;
                height: 400px;
                overflow-y: auto;
                padding: 20px;
                margin-bottom: 20px;
                background: #f8f9fa;
            }
            
            .message {
                margin: 15px 0;
                padding: 15px;
                border-radius: 15px;
                max-width: 80%;
                animation: fadeIn 0.3s ease-in;
            }
            
            .user-message {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                margin-left: auto;
                text-align: right;
            }
            
            .bot-message {
                background: #e3f2fd;
                color: #333;
                border-left: 4px solid #2196f3;
            }
            
            .controls {
                display: flex;
                gap: 15px;
                align-items: center;
                justify-content: center;
                flex-wrap: wrap;
            }
            
            .voice-btn {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                border: none;
                padding: 15px 30px;
                border-radius: 50px;
                font-size: 1.1em;
                cursor: pointer;
                transition: all 0.3s ease;
                box-shadow: 0 4px 15px rgba(0, 0, 0, 0.2);
            }
            
            .voice-btn:hover {
                transform: translateY(-2px);
                box-shadow: 0 6px 20px rgba(0, 0, 0, 0.3);
            }
            
            .voice-btn:disabled {
                background: #ccc;
                cursor: not-allowed;
                transform: none;
            }
            
            .listening {
                background: linear-gradient(135deg, #ff6b6b 0%, #ee5a24 100%);
                animation: pulse 1s infinite;
            }
            
            .processing {
                background: linear-gradient(135deg, #feca57 0%, #ff9ff3 100%);
            }
            
            .status {
                text-align: center;
                margin: 15px 0;
                font-weight: bold;
                color: #666;
            }
            
            .clear-btn {
                background: #6c757d;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 25px;
                cursor: pointer;
                font-size: 0.9em;
                transition: background 0.3s ease;
            }
            
            .clear-btn:hover {
                background: #5a6268;
            }
            
            @keyframes fadeIn {
                from { opacity: 0; transform: translateY(10px); }
                to { opacity: 1; transform: translateY(0); }
            }
            
            @keyframes pulse {
                0% { transform: scale(1); }
                50% { transform: scale(1.05); }
                100% { transform: scale(1); }
            }
            
            .error {
                background: #ffebee;
                color: #c62828;
                border-left: 4px solid #f44336;
                padding: 15px;
                border-radius: 5px;
                margin: 10px 0;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🎤 Speech Chat</h1>
                <p>Click the button and speak to chat with AI</p>
            </div>
            
            <div class="chat-container" id="chatContainer">
                <div class="message bot-message">
                    <strong>AI Assistant:</strong> Hello! I'm ready to chat. Click the microphone button and start speaking!
                </div>
            </div>
            
            <div class="status" id="status">Ready to listen...</div>
            
            <div class="controls">
                <button class="voice-btn" id="voiceBtn" onclick="toggleSpeechRecognition()">
                    🎤 Start Speaking
                </button>
                <button class="clear-btn" onclick="clearChat()">
                    🗑️ Clear Chat
                </button>
            </div>
        </div>

        <script>
            let recognition;
            let isListening = false;
            let conversationHistory = [];
            
            // Initialize speech recognition
            function initSpeechRecognition() {
                if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
                    showError('Speech recognition not supported in this browser. Please use Chrome or Edge.');
                    return false;
                }
                
                const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
                recognition = new SpeechRecognition();
                recognition.continuous = false;
                recognition.interimResults = false;
                recognition.lang = 'en-US';
                
                recognition.onstart = function() {
                    updateStatus('Listening... Speak now!');
                    updateVoiceButton(true);
                };
                
                recognition.onresult = function(event) {
                    const transcript = event.results[0][0].transcript;
                    addMessage('user', transcript);
                    sendToBot(transcript);
                };
                
                recognition.onerror = function(event) {
                    console.error('Speech recognition error:', event.error);
                    updateStatus('Error: ' + event.error);
                    updateVoiceButton(false);
                };
                
                recognition.onend = function() {
                    updateVoiceButton(false);
                    if (!isListening) {
                        updateStatus('Ready to listen...');
                    }
                };
                
                return true;
            }
            
            function toggleSpeechRecognition() {
                if (!recognition) {
                    if (!initSpeechRecognition()) return;
                }
                
                if (isListening) {
                    recognition.stop();
                    isListening = false;
                } else {
                    recognition.start();
                    isListening = true;
                }
            }
            
            function updateVoiceButton(listening) {
                const btn = document.getElementById('voiceBtn');
                if (listening) {
                    btn.textContent = '🛑 Stop Listening';
                    btn.classList.add('listening');
                } else {
                    btn.textContent = '🎤 Start Speaking';
                    btn.classList.remove('listening', 'processing');
                }
            }
            
            function updateStatus(message) {
                document.getElementById('status').textContent = message;
            }
            
            function addMessage(sender, message) {
                const chatContainer = document.getElementById('chatContainer');
                const messageDiv = document.createElement('div');
                messageDiv.className = `message ${sender === 'user' ? 'user-message' : 'bot-message'}`;
                
                const senderLabel = sender === 'user' ? 'You' : 'AI Assistant';
                messageDiv.innerHTML = `<strong>${senderLabel}:</strong> ${message}`;
                
                chatContainer.appendChild(messageDiv);
                chatContainer.scrollTop = chatContainer.scrollHeight;
            }
            
            function showError(message) {
                const chatContainer = document.getElementById('chatContainer');
                const errorDiv = document.createElement('div');
                errorDiv.className = 'error';
                errorDiv.textContent = message;
                chatContainer.appendChild(errorDiv);
                chatContainer.scrollTop = chatContainer.scrollHeight;
            }
            
            async function sendToBot(message) {
                updateStatus('Processing...');
                const btn = document.getElementById('voiceBtn');
                btn.classList.add('processing');
                
                try {
                    const response = await fetch('/chat', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                        },
                        body: JSON.stringify({
                            message: message,
                            conversation_history: conversationHistory
                        })
                    });
                    
                    if (!response.ok) {
                        throw new Error(`HTTP error! status: ${response.status}`);
                    }
                    
                    const data = await response.json();
                    
                    if (data.status === 'success') {
                        addMessage('bot', data.response);
                        conversationHistory.push({role: 'user', content: message});
                        conversationHistory.push({role: 'assistant', content: data.response});
                        
                        // Speak the response
                        speakText(data.response);
                    } else {
                        showError('Error: ' + data.response);
                    }
                } catch (error) {
                    console.error('Error:', error);
                    showError('Failed to get response from server: ' + error.message);
                } finally {
                    btn.classList.remove('processing');
                    updateStatus('Ready to listen...');
                }
            }
            
            function speakText(text) {
                if ('speechSynthesis' in window) {
                    const utterance = new SpeechSynthesisUtterance(text);
                    utterance.rate = 0.9;
                    utterance.pitch = 1;
                    utterance.volume = 1;
                    
                    utterance.onstart = function() {
                        updateStatus('Speaking...');
                    };
                    
                    utterance.onend = function() {
                        updateStatus('Ready to listen...');
                    };
                    
                    speechSynthesis.speak(utterance);
                } else {
                    showError('Text-to-speech not supported in this browser');
                }
            }
            
            function clearChat() {
                const chatContainer = document.getElementById('chatContainer');
                chatContainer.innerHTML = `
                    <div class="message bot-message">
                        <strong>AI Assistant:</strong> Hello! I'm ready to chat. Click the microphone button and start speaking!
                    </div>
                `;
                conversationHistory = [];
                updateStatus('Ready to listen...');
            }
            
            // Initialize on page load
            window.onload = function() {
                if (!initSpeechRecognition()) {
                    showError('Speech recognition not available. Please use a supported browser like Chrome or Edge.');
                }
            };
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)

@app.post("/chat", response_model=ChatResponse)
async def chat_with_bot(request: ChatRequest):
    """Process chat message and return AI response"""
    try:
        # Prepare messages for OpenAI
        messages = [
            {"role": "system", "content": "You are a helpful AI assistant. Keep your responses conversational and concise, as they will be spoken aloud."}
        ]
        
        # Add conversation history
        if request.conversation_history:
            messages.extend(request.conversation_history)
        
        # Add current message
        messages.append({"role": "user", "content": request.message})
        
        # Get response from OpenAI
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=messages,
            max_tokens=150,
            temperature=0.7
        )
        
        ai_response = response.choices[0].message.content
        
        return ChatResponse(
            response=ai_response,
            status="success"
        )
        
    except Exception as e:
        print(f"Error in chat endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing request: {str(e)}")

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "message": "Speech-to-Speech Chatbot is running"}

if __name__ == "__main__":
    print("Starting Speech-to-Speech Chatbot...")
    print("Make sure to set your OPENAI_API_KEY environment variable")
    uvicorn.run(app, host="0.0.0.0", port=8000)