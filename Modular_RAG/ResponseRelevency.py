import os
import uuid
import json
import mlflow
import logging
import numpy as np
from openai import OpenAI
from rouge_score import rouge_scorer
from nltk.translate.bleu_score import sentence_bleu, SmoothingFunction
from sklearn.metrics.pairwise import cosine_similarity
from dotenv import load_dotenv
from llama_index.core.utils import count_tokensx
# Set Up Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Load Environment Variables
load_dotenv()

# Initialize OpenAI API Key
openai = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Initialize MLFlow
mlflow.set_tracking_uri("http://127.0.0.1:5000")
mlflow.set_experiment("Excalibur Phase II - RAG")

class ResponseRelevancyTester:
    """
    Class to test the response relevancy of a RAG system using multiple metrics.
    """

    def __init__(self):
        self.openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.rouge_scorer = rouge_scorer.RougeScorer(['rouge1', 'rouge2'], use_stemmer=True)

    def GetOpenAIEmbedding(self, text: str) -> list:
        """
        Generate Embeddings using OpenAI's text-embedding-3-small Model.
        """
        try:
            response = self.openai_client.embeddings.create(
                model="text-embedding-3-small",
                input=text
            )
            return response.data[0].embedding
        except Exception as e:
            logging.error(f"Error Generating OpenAI Embedding: {e}")
            return []

    def CalculateBLEU(self, reference: str, candidate: str) -> float:
        """
        Calculate BLEU Score between Reference and Candidate Responses.
        """
        try:
            reference_tokens = [reference.split()]
            candidate_tokens = candidate.split()
            smoothing = SmoothingFunction().method1
            bleu_score = sentence_bleu(reference_tokens, candidate_tokens, weights=(0.25, 0.25, 0.25, 0.25), smoothing_function=smoothing)
            return bleu_score
        except Exception as e:
            logging.error(f"Error Calculating BLEU Score: {e}")
            return 0.0

    def CalculateRouge(self, reference: str, candidate: str) -> dict:
        """
        Calculate ROUGE-1 and ROUGE-2 scores.
        """
        try:
            scores = self.rouge_scorer.score(reference, candidate)
            return {
                'rouge1': scores['rouge1'].fmeasure,
                'rouge2': scores['rouge2'].fmeasure
            }
        except Exception as e:
            logging.error(f"Error Calculating ROUGE Scores: {e}")
            return {'rouge1': 0.0, 'rouge2': 0.0}

    def CalculateCosineSimilarity(self, reference: str, candidate: str) -> float:
        """
        Calculate Cosine Similarity between Reference and Candidate Embeddings using text-embedding-3-small.
        """
        try:
            ref_embedding = self.GetOpenAIEmbedding(reference)
            cand_embedding = self.GetOpenAIEmbedding(candidate)
            if not ref_embedding or not cand_embedding:
                return 0.0
            similarity = cosine_similarity([ref_embedding], [cand_embedding])[0][0]
            return float(similarity)
        except Exception as e:
            logging.error(f"Error Calculating Cosine Similarity: {e}")
            return 0.0

    def CalculateLLMScore(self, query: str, reference: str, candidate: str) -> float:
        """
        Use an LLM to Score the Relevancy of the Candidate Response to the Query.
        """
        try:
            prompt = f"""
            You are an Evaluation Agent. Score the relevancy of the Candidate Response to the query on a Scale of 0 to 1, where 1 is Highly Relevant and 0 is Irrelevant.
            Query: {query}
            Reference Response: {reference}
            Candidate Response: {candidate}
            Generate a Similarity Score on the basis of Reference Response and Candidate Response between 0 to 1.
            Response Format on the Number. (e.g., 0.208333, 0.855843)
            """
            response = openai.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "system", "content": prompt}],
                temperature=0.2
            )
            score = float(response.choices[0].message.content.strip())
            return score
        except Exception as e:
            logging.error(f"Error Calculating LLM Score: {e}")
            return 0.0
        
    def CalculateHallucinationRate(self, reference: str, candidate: str) -> float:
        prompt = f"""
You are an evaluation agent.  A candidate answer may contain unsupported
or invented information (hallucinations).  Given the reference and candidate answers,
estimate on a scale from 0.0 (no hallucination) to 1.0 (completely hallucinated)
what fraction of the candidate is hallucinated.  Respond with exactly the number.
Reference:
{reference}

Candidate:
{candidate}

Answer:"""
        try:
            resp = self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
            )
            raw = resp.choices[0].message.content.strip()
            rate = float(raw)
        except Exception as e:
            logging.error(f"Error parsing hallucination rate (‘{raw}’): {e}")
            rate = 0.0
        return max(0.0, min(1.0, rate))
    
    def EvaluateResponse(self, query: str, original_response: str, rag_response: str) -> dict:
        """
        Evaluate RAG Response against Original Response using Multiple Metrics.
        """
        try:
            bleu_score = self.CalculateBLEU(original_response, rag_response)
            rouge_scores = self.CalculateRouge(original_response, rag_response)
            cosine_sim = self.CalculateCosineSimilarity(original_response, rag_response)
            llm_score = self.CalculateLLMScore(query, original_response, rag_response)
            hallucination_rate = self.CalculateHallucinationRate(original_response, rag_response)
            return {
                'query': query,
                'original_response': original_response,
                'rag_response': rag_response,
                'bleu_score': bleu_score,
                'rouge1_score': rouge_scores['rouge1'],
                'rouge2_score': rouge_scores['rouge2'],
                'cosine_similarity': cosine_sim,
                'llm_score': llm_score,
                'hallucination_rate': hallucination_rate
            }
        except Exception as e:
            logging.error(f"Error evaluating response: {e}")
            return {}

    def LogToMLFlow(self, metrics: dict):
        """
        Log Evaluation Metrics to MLFlow.
        """
        try:
            with mlflow.start_run(run_name=f"Relevancy_Test_{uuid.uuid4()}", nested=True):
                mlflow.log_param("Query", metrics.get('query', 'N/A'))
                mlflow.log_param("Original Response", metrics.get('original_response', 'N/A'))
                mlflow.log_param("RAG Response", metrics.get('rag_response', 'N/A'))
                mlflow.log_metric("Bleu Score", metrics.get('bleu_score', 0.0))
                mlflow.log_metric("Rouge1 Score", metrics.get('rouge1_score', 0.0))
                mlflow.log_metric("Rouge2 Score", metrics.get('rouge2_score', 0.0))
                mlflow.log_metric("Cosine Similarity", metrics.get('cosine_similarity', 0.0))
                mlflow.log_metric("LLM Score", metrics.get('llm_score', 0.0))
                mlflow.log_metric("Hallucination Rate", metrics.get('hallucination_rate', 0.0))
                logging.info("Metrics logged to MLFlow successfully.")
        except Exception as e:
            logging.error(f"Error Logging to MLFlow: {e}")

    def RunEvaluation(self, query: str, rag_response: str) -> None:
        """
        Run Evaluation for Test Cases.
        Each Test Case should be a Tuple of (query, original_response, rag_response).
        """
        try:
            with open("QuestionAnswerSet.json", 'r') as file:
                data = json.load(file)

            questions = [ans['Question'] for ans in data['Civil Litigation Questions']]
            answers = [ans['Answer'] for ans in data['Civil Litigation Questions']]

            original_response = None
            for idx in range(0, len(questions)):
                if query == questions[idx]:
                    original_response = answers[idx]

            if original_response is not None:
               metrics = self.EvaluateResponse(query, original_response, rag_response)

               self.LogToMLFlow(metrics)
   
               logging.info(f"Evaluated Query: {query}")
               logging.info(f"Metrics: {metrics}")

            else:
                logging.info(f"Not Test Case Found for Query: {query}")
        except Exception as e:
            logging.error(f"Error Running Evaluation: {e}")
            
    def calculate_llm_token_count(self, model_name: str, query: str, original_response: str, rag_response: str) -> int:
        """
        Calculate the number of tokens in the query, original response, and rag response.
        """
        try:
            query_tokens = count_tokens(query)
            original_response_tokens = count_tokens(original_response)
            rag_response_tokens = count_tokens(rag_response)
            return query_tokens + original_response_tokens + rag_response_tokens
        except Exception as e:
            logging.error(f"Error Calculating LLM Token Count: {e}")
            return 0