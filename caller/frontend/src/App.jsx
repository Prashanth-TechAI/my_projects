import AudioWidget from './components/AudioWidget'

function App() {
    return (
        <div className="min-h-screen bg-slate-900 text-white flex flex-col items-center justify-center p-4">
            <header className="mb-12 text-center">
                <h1 className="text-4xl md:text-6xl font-black bg-gradient-to-r from-cyan-400 to-purple-500 text-transparent bg-clip-text mb-4">
                    ANTIGRAVITY
                </h1>
                <p className="text-slate-400 text-lg">Web-Based Voice AI Agent</p>
            </header>

            <main className="w-full max-w-md">
                <div className="bg-slate-800/50 backdrop-blur-lg rounded-3xl p-8 border border-slate-700 shadow-2xl">
                    <AudioWidget />
                </div>
            </main>

            <footer className="mt-12 text-slate-600 text-sm">
                Powered by OpenAI & Sarvam AI
            </footer>
        </div>
    )
}

export default App
