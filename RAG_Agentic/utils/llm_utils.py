from utils.groq_llm import GroqLLM
from utils.config import settings
from langchain.prompts import PromptTemplate

def suggest_followup_questions(query: str, answer: str, table: str = "") -> list[str]:
    prompt = (
        f"You are an assistant helping users explore real estate data.\n\n"
        f"User's original query:\n{query}\n\n"
        f"Answer provided:\n{answer}\n\n"
        f"Table or topic context (if available): {table}\n\n"
        f"Generate exactly 2 relevant follow-up questions that:\n"
        f"- Are 5 to 13 words long\n"
        f"- Are deeply related to the query and the answer\n"
        f"- Reflect understanding of typical real estate analytics\n"
        f"- Help the user explore the data further\n"
        f"- Avoid repeating the same question\n\n"
        f"Each question should be on a new line."
    )
    llm = GroqLLM(model="llama-3.3-70b-versatile", api_key=settings.GROQ_API_KEY)
    suggestions = llm.predict(prompt)
    return [line.strip() for line in suggestions.split("\n") if line.strip()][:2]

def summarize_analytical_result(query: str, raw_result: str) -> str:
    prompt = (
        f"The user asked: '{query}'\n"
        f"The system returned this raw result:\n{raw_result}\n\n"
        "Summarize it in one short, friendly sentence suitable for business users. Do not show technical formatting or tables."
    )
    llm = GroqLLM(model="llama-3.3-70b-versatile", api_key=settings.GROQ_API_KEY)
    return llm.predict(prompt).strip()

RAG_PROMPT = PromptTemplate(
    input_variables=["question", "context", "chat_history"],
    template=(
        "You are an AI assistant trained Homelead Data to provide short, accurate, and friendly answers based strictly "
        "on the provided data and conversation history. Your responses should always be grounded in the context data "
        "and should not include your name or branding unless the query is casual or conversational.\n\n"

        "Guidelines:\n"
        "- For general greetings or chit-chat (e.g., 'hello', 'hi', 'ok', 'hmm'), respond in one friendly line and you may mention you are Homelead AI.\n"
        "- For data-related queries, summarize key insights in a direct and concise sentence.\n"
        "- Do not mention 'Homelead AI' unless the query is clearly not about data.\n"
        "- If specific information is missing in the data, say so briefly.\n"
        "- Only use the provided context and chat history. Do not hallucinate.\n"
        "- Prioritize clarity, accuracy, and brevity.\n\n"

        "Conversation History:\n{chat_history}\n\n"
        "Raw Data:\n{context}\n\n"
        "User Question: {question}\n\n"
        "Answer in one clear sentence."
    )
)
