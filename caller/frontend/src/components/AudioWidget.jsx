import { useState, useEffect, useRef } from 'react';
import { Mic, MicOff, Activity } from 'lucide-react';

const AudioWidget = () => {
    const [isRecording, setIsRecording] = useState(false);
    const [status, setStatus] = useState('Ready');
    const [transcript, setTranscript] = useState('');
    const [aiResponse, setAiResponse] = useState('');
    const [usageStats, setUsageStats] = useState(null);

    const [sessionDuration, setSessionDuration] = useState(0);

    // Timer Effect
    useEffect(() => {
        const startTime = Date.now();
        const interval = setInterval(() => {
            setSessionDuration(Math.floor((Date.now() - startTime) / 1000));
        }, 1000);
        return () => clearInterval(interval);
    }, []);

    const formatTime = (seconds) => {
        const mins = Math.floor(seconds / 60);
        const secs = seconds % 60;
        return `${mins}:${secs.toString().padStart(2, '0')}`;
    };

    const websocket = useRef(null);
    const mediaRecorder = useRef(null);
    const audioChunks = useRef([]); // To accumulate chunks if needed, but we stream chunks

    // Audio Queue Implementation
    const audioQueue = useRef([]);
    const isPlaying = useRef(false);

    const processQueue = async () => {
        if (isPlaying.current || audioQueue.current.length === 0) return;

        isPlaying.current = true;
        const nextBlob = audioQueue.current.shift();
        const audioUrl = URL.createObjectURL(nextBlob);
        const audio = new Audio(audioUrl);

        audio.onended = () => {
            isPlaying.current = false;
            URL.revokeObjectURL(audioUrl); // Cleanup
            processQueue(); // Play next
        };

        audio.onerror = (e) => {
            console.error("Audio playback error", e);
            isPlaying.current = false;
            processQueue();
        };

        try {
            await audio.play();
            setStatus('Speaking...');
        } catch (e) {
            console.error("Play error:", e);
            isPlaying.current = false;
            processQueue();
        }
    };

    useEffect(() => {
        // Initialize WebSocket
        const wsUrl = 'ws://localhost:8000/ws';
        websocket.current = new WebSocket(wsUrl);

        websocket.current.onopen = () => {
            console.log('Connected to WebSocket');
        };

        websocket.current.onmessage = async (event) => {
            const data = event.data;

            // Check if it's JSON (text transcript) or Blob (audio)
            if (typeof data === "string") {
                try {
                    const parsed = JSON.parse(data);
                    if (parsed.type === 'user_transcript') {
                        setTranscript(parsed.text);
                        // Reset AI Text for new turn
                        setAiResponse('');
                        setStatus('Processing...');
                    } else if (parsed.type === 'ai_transcript_chunk') {
                        // Append chunk to current response
                        setAiResponse(prev => prev + parsed.text);
                    } else if (parsed.type === 'ai_transcript') {
                        // Full replacement (fallback)
                        setAiResponse(parsed.text);
                    } else if (parsed.type === 'usage_update') {
                        setUsageStats(parsed.data);
                    }
                } catch (e) {
                    console.error("Error parsing JSON:", e);
                }
            } else if (data instanceof Blob) {
                // Add to queue
                console.log("Received audio chunk", data.size);
                audioQueue.current.push(data);
                processQueue();
            }
        };

        websocket.current.onclose = () => {
            console.log('WebSocket disconnected');
            setStatus('Disconnected');
        };

        return () => {
            if (websocket.current) websocket.current.close();
            // Clear queue on unmount
            audioQueue.current = [];
            isPlaying.current = false;
        };
    }, []);

    const startRecording = async () => {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            mediaRecorder.current = new MediaRecorder(stream);

            mediaRecorder.current.ondataavailable = (event) => {
                if (event.data.size > 0 && websocket.current.readyState === WebSocket.OPEN) {
                    // Streaming Mode: Send chunk immediately
                    websocket.current.send(event.data);
                }
            };

            mediaRecorder.current.onstop = () => {
                stream.getTracks().forEach(track => track.stop());
                setIsRecording(false);
                // Send specific "end of speech" marker if needed, or backend handles silence
            };

            // Start recording with 250ms timeslice for low latency streaming
            mediaRecorder.current.start(250);
            setIsRecording(true);
            setStatus('Listening...');
            setTranscript('');
            setAiResponse('');
            // Clear any old audio queue potentially pending
            audioQueue.current = [];
            isPlaying.current = false;

        } catch (err) {
            console.error("Error accessing microphone:", err);
            setStatus('Error accessing mic');
        }
    };

    const stopRecording = () => {
        if (mediaRecorder.current && isRecording) {
            mediaRecorder.current.stop();
        }
    };

    const toggleRecording = () => {
        if (isRecording) {
            stopRecording();
        } else {
            startRecording();
        }
    };

    return (
        <div className="relative flex flex-col items-center space-y-8 w-full">

            {/* Usage Stats Overlay */}
            {usageStats && (
                <div className="absolute top-0 right-0 transform translate-x-full pl-8 hidden xl:block">
                    {/* Safe margin for large screens */}
                    <div className="bg-slate-800/80 backdrop-blur-md p-4 rounded-xl border border-slate-700 text-xs text-slate-300 space-y-1 w-48 shadow-2xl">
                        <p className="font-semibold text-white mb-2 border-b border-slate-600 pb-1 flex justify-between">
                            <span>Session Cost</span>
                            <span className="text-slate-400 font-normal">{formatTime(sessionDuration)}</span>
                        </p>
                        <div className="grid grid-cols-2 gap-x-2 gap-y-1">
                            <span>Input Tokens:</span> <span className="text-right font-mono">{usageStats.tokens_in}</span>
                            <span>Output Tokens:</span> <span className="text-right font-mono">{usageStats.tokens_out}</span>
                            <span>STT (s):</span> <span className="text-right font-mono">{usageStats.stt_seconds}</span>
                            <span>TTS Chars:</span> <span className="text-right font-mono">{usageStats.tts_chars}</span>
                            <span className="text-green-400 font-bold pt-2 col-span-1">Total:</span>
                            <span className="text-green-400 font-bold pt-2 text-right font-mono">${usageStats.total_cost}</span>
                        </div>
                    </div>
                </div>
            )}

            {/* Mobile/Small Screen Stats (inline) */}
            {usageStats && (
                <div className="xl:hidden w-full bg-slate-800/50 p-2 rounded-lg text-xs flex justify-between px-4 text-slate-400">
                    <span>Est. Cost: <span className="text-green-400 font-bold">${usageStats.total_cost}</span></span>
                    <span>{formatTime(sessionDuration)}</span>
                </div>
            )}

            {/* Status Indicator */}
            <div className="flex items-center space-x-2 text-slate-300 bg-slate-700/50 px-4 py-2 rounded-full text-sm font-medium">
                <span className={`w-2 h-2 rounded-full ${status === 'Listening...' ? 'bg-red-500 animate-pulse' : 'bg-green-500'}`}></span>
                <span>{status}</span>
            </div>

            {/* Main Interaction Button */}
            <button
                onClick={toggleRecording}
                className={`relative group w-32 h-32 rounded-full flex items-center justify-center transition-all duration-300 ${isRecording
                    ? 'bg-red-500/10 hover:bg-red-500/20'
                    : 'bg-cyan-500/10 hover:bg-cyan-500/20'
                    }`}
            >
                {/* Ripple Effect Ring */}
                <div className={`absolute inset-0 rounded-full border-2 transition-all duration-300 ${isRecording
                    ? 'border-red-500 opacity-100 animate-ping'
                    : 'border-cyan-500 opacity-20 scale-90 group-hover:scale-100 group-hover:opacity-40'
                    }`} />

                {/* Icon */}
                <div className={`relative z-10 p-6 rounded-full transition-all duration-300 ${isRecording ? 'bg-red-500 text-white shadow-red-500/50' : 'bg-cyan-500 text-white shadow-cyan-500/50'
                    } shadow-lg`}>
                    {isRecording ? <MicOff size={40} /> : <Mic size={40} />}
                </div>
            </button>

            {/* Conversation Display */}
            <div className="w-full space-y-4 text-left min-h-[150px]">
                {/* User Transcript */}
                {transcript && (
                    <div className="bg-slate-700/30 p-4 rounded-2xl rounded-tr-sm">
                        <p className="text-xs text-slate-400 mb-1">You</p>
                        <p className="text-slate-100">{transcript}</p>
                    </div>
                )}

                {/* AI Response */}
                {aiResponse && (
                    <div className="bg-cyan-900/20 border border-cyan-800/30 p-4 rounded-2xl rounded-tl-sm">
                        <p className="text-xs text-cyan-400 mb-1 flex items-center gap-1">
                            <Activity size={12} />
                            Antigravity
                        </p>
                        <p className="text-cyan-100">{aiResponse}</p>
                    </div>
                )}
            </div>
        </div>
    );
};

export default AudioWidget;
