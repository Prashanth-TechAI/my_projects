# services/company_index.py
import logging
from services.mongo_service import find_company_doc
from services.llm_service import set_selected_company_collection
from services.analysis_service import set_selected_company_schema
from utils.config import sanitize_company_name

def select_company(company_identifier: str) -> str:
    """
    Finds the company doc by ID or name, then configures:
      1) Qdrant collection name (for RAG)
      2) Postgres schema name (for Pandas AI)
    """
    company_doc = find_company_doc(company_identifier)
    if not company_doc:
        raise ValueError(f"Company not found for identifier '{company_identifier}'")
    
    company_name = company_doc.get("name", "unknown_company")
    sanitized = sanitize_company_name(company_name)

    # 1) For Qdrant (semantic pipeline)
    set_selected_company_collection(sanitized)

    # 2) For Postgres (analytical pipeline)
    set_selected_company_schema(sanitized)

    msg = (
        f"Selected company: {company_name} "
        f"(Qdrant collection: {sanitized}, Postgres schema: {sanitized})"
    )
    logging.info(msg)
    return msg