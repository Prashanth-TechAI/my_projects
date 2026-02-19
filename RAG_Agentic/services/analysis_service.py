import logging
import pandas as pd
import re
import yaml
from datetime import datetime, date, time, timedelta
from typing import List, Tuple, Optional
from types import SimpleNamespace

from pandasai import SmartDataframe, SmartDatalake
from langchain_groq.chat_models import ChatGroq
from utils.llm_utils import suggest_followup_questions, summarize_analytical_result
from utils.config import settings
from utils.postgres_utils import get_pg_connection, REQUIRED_FIELDS
from utils.time_normalizer import normalize_time_references

# Load column-level table prompts
with open("utils/table_prompts.yaml", "r") as f:
    TABLE_PROMPTS = yaml.safe_load(f)

_SELECTED_COMPANY_SCHEMA = None

def set_selected_company_schema(schema_name: str):
    global _SELECTED_COMPANY_SCHEMA
    _SELECTED_COMPANY_SCHEMA = schema_name

def get_selected_company_schema() -> str:
    return _SELECTED_COMPANY_SCHEMA or settings.COMPANY_SCHEMA

def get_column_prompt(table: str) -> str:
    base_prompt = TABLE_PROMPTS.get(table.lower(), "")
    fields = REQUIRED_FIELDS.get(table.lower(), [])
    if fields:
        base_prompt += f"\n\nAvailable columns in `{table}`:\n"
        for col in fields:
            base_prompt += f"- {col}\n"
    return base_prompt

class AnalysisService:
    def __init__(self):
        self.llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            api_key=settings.GROQ_API_KEY
        )
        self.logger = logging.getLogger(__name__)

        now = datetime.now()
        today_date = now.date()
        today_time = now.time()

        safe_datetime = SimpleNamespace(
            now=lambda: now,
            today=lambda: now,
            timedelta=timedelta,
            date=date,
            time=time
        )

        safe_globals = {
            "today_date": today_date,
            "today_time": today_time,
            "now": now,
            "datetime": safe_datetime,
            "date": date,
            "timedelta": timedelta,
            "datetime.today": lambda: now,
            "datetime.now": lambda: now,
            "pd": {"to_datetime": pd.to_datetime}
        }

        self.system_prompt = """
        You are a domain expert analyst working with real estate data.

        IMPORTANT INSTRUCTIONS – DO NOT IGNORE

        1. Use ONLY `property-bookings` for questions about sales/bookings/conversions.
           A sale means:
             - bookingType == 'Final Booking'
             - bookingPaymentStatus == 'Paid'
             - status == 'Active'

        2. Use `property-payments` (where paymentStatus == 'Paid') ONLY for monetary/revenue questions.

        3. Use appropriate date fields:
           - bookingDate, receivedOn, createdAt, startDate, endDate

        4. Use these safe datetime globals ONLY:
           - today_date, now, timedelta, datetime
           - Do NOT use datetime.now(), datetime.today(), pd.Timestamp.now(), or pd.DateOffset

        5. Allowed time parsing: pd.to_datetime ONLY

        6. NEVER use or import: io, base64, matplotlib, seaborn, plotly, tight_layout

        7. NEVER generate plots. Return text/numeric summaries only.

        8. Always check if a column exists before using it.

        9. If a date phrase is provided (e.g., last year), assume it has already been converted to an explicit range.
        """

        self.pandasai_config = {
            "llm": self.llm,
            "api_key": None,
            "custom_prompt": self.system_prompt,
            "globals": safe_globals
        }

    def get_response(self, query: str) -> Tuple[str, List[str]]:
        schema = get_selected_company_schema()
        query = normalize_time_references(query)
        tables = self.select_tables(query)
        answer = None
        field, name = self.parse_structured_query(query)

        try:
            if field and name and len(tables) == 1:
                answer = self.run_structured_query(schema, tables[0], field, name)
            if not answer and len(tables) == 1:
                answer = self.analyze_single_table(schema, tables[0], query)
            if not answer and len(tables) > 1:
                answer = self.analyze_multi_table(schema, tables, query)
            if not answer:
                fallback_tables = list(REQUIRED_FIELDS.keys())
                answer = self.analyze_multi_table(schema, fallback_tables, query)
            if not answer:
                answer = "Sorry, no data could be found for your request. Please ensure your query is accurate or try a different question."
        except Exception as e:
            self.logger.error("[Analysis Error] %s", e)
            answer = "Sorry, something went wrong while analyzing your request. Please try rephrasing it."

        if isinstance(answer, str) and any(char.isdigit() for char in answer):
            try:
                answer = summarize_analytical_result(query, answer)
            except Exception as e:
                self.logger.warning("[Summarizer] %s", e)

        followups = suggest_followup_questions(query, answer, tables[0] if len(tables) == 1 else None)
        return answer, followups

    def analyze_single_table(self, schema: str, table: str, query: str) -> Optional[str]:
        try:
            df = self.load_data(schema, table)
            if df is not None and not df.empty:
                df = self.preprocess_dataframe(df)
                prompt = self.system_prompt + "\n\n" + get_column_prompt(table)
                column_list = df.columns.tolist()
                prompt += f"\n\nColumns available in this table: {column_list}\nAlways check if a column exists in this list before using it in code.\n"
                config = dict(self.pandasai_config)
                config["custom_prompt"] = prompt
                smart_df = SmartDataframe(df, config=config)
                return str(smart_df.chat(query)).strip()
        except Exception as e:
            self.logger.error("[SmartDataframe] %s", e)
            return "Sorry, we couldn't process your request on that table."
        return None

    def analyze_multi_table(self, schema: str, tables: List[str], query: str) -> Optional[str]:
        smart_dfs = []
        for table in tables:
            try:
                df = self.load_data(schema, table)
                if df is not None and not df.empty:
                    df = self.preprocess_dataframe(df)
                    prompt = self.system_prompt + "\n\n" + get_column_prompt(table)
                    config = dict(self.pandasai_config)
                    config["custom_prompt"] = prompt
                    smart_dfs.append(SmartDataframe(df, config=config))
            except Exception as e:
                self.logger.warning("[Datalake Prep] Skipping %s: %s", table, e)

        try:
            if smart_dfs:
                datalake = SmartDatalake(smart_dfs, config=self.pandasai_config)
                return str(datalake.chat(query)).strip()
        except Exception as e:
            self.logger.error("[SmartDatalake] %s", e)
            return "We encountered an error analyzing data from multiple sources. Please simplify your query."
        return None

    def parse_structured_query(self, query: str) -> Tuple[Optional[str], Optional[str]]:
        pattern = r"what\\s+is\\s+the\\s+email\\s+of\\s+([\\w\\s]+)(?:\\s+from\\s+leads)?"
        match = re.search(pattern, query.lower())
        if match:
            name = "".join(c for c in match.group(1).strip() if c.isalnum() or c.isspace())
            return "email", name
        return None, None

    def select_tables(self, query: str) -> List[str]:
        query_lower = query.lower()
        table_keywords = {
            "leads": ["lead", "leads", "prospect", "inquiry", "client", "customer"],
            "lead-assignments": ["assignment", "assignments", "assignee", "distribution"],
            "projects": ["project", "projects", "scheme", "site"],
            "properties": ["property", "properties", "unit", "building", "apartment"],
            "lands": ["land", "plot", "acre", "terrain"],
            "property-bookings": ["sale", "sales", "booking", "reservation", "conversion"],
            "property-payments": ["property-payment", "transaction", "installment", "revenue"],
            "broker-payments": ["broker", "commission", "agent", "broker commission"],
            "tenants": ["tenant", "renter", "leaseholder"],
            "rent-payments": ["rent", "lease", "monthly payment"],
            "brokers": ["broker", "channel partner"],
            "general-expenses": ["expense", "salary", "payout", "cost"],
        }
        matched_tables = {table for table, keywords in table_keywords.items() if any(k in query_lower for k in keywords)}
        if "sales" in query_lower and "revenue" not in query_lower:
            return ["property-bookings"]
        return list(matched_tables)

    def load_data(self, schema: str, table: str) -> Optional[pd.DataFrame]:
        try:
            conn = get_pg_connection()
            sql = f'SELECT * FROM "{schema}"."{table}"'
            df = pd.read_sql_query(sql, conn)
            conn.close()
            return df
        except Exception as e:
            self.logger.error("[DB Load] %s.%s -> %s", schema, table, e)
            return None

    def preprocess_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        for col in df.columns:
            try:
                converted = pd.to_numeric(df[col], errors="coerce")
                if converted.notnull().mean() > 0.7:
                    df[col] = converted
            except Exception as e:
                self.logger.warning("[Preprocess] Column: %s -> %s", col, e)
        return df
