import re
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta

def normalize_time_references(query: str) -> str:
    today = datetime.now().date()

    def replace_pattern(pattern: str, replacement: str):
        return re.sub(pattern, replacement, query, flags=re.IGNORECASE)

    # Simple keywords
    query = replace_pattern(r'\btoday\b', today.strftime('%Y-%m-%d'))
    query = replace_pattern(r'\byesterday\b', (today - timedelta(days=1)).strftime('%Y-%m-%d'))

    # Last N days
    match = re.search(r'\blast\s+(\d+)\s+days?\b', query, flags=re.IGNORECASE)
    if match:
        n = int(match.group(1))
        start = (today - timedelta(days=n)).strftime('%Y-%m-%d')
        end = today.strftime('%Y-%m-%d')
        query = replace_pattern(r'\blast\s+\d+\s+days?\b', f"between {start} and {end}")

    # Next N days
    match = re.search(r'\bnext\s+(\d+)\s+days?\b', query, flags=re.IGNORECASE)
    if match:
        n = int(match.group(1))
        start = today.strftime('%Y-%m-%d')
        end = (today + timedelta(days=n)).strftime('%Y-%m-%d')
        query = replace_pattern(r'\bnext\s+\d+\s+days?\b', f"between {start} and {end}")

    # Last N months
    match = re.search(r'\blast\s+(\d+)\s+months?\b', query, flags=re.IGNORECASE)
    if match:
        n = int(match.group(1))
        start = (today - relativedelta(months=n)).strftime('%Y-%m-%d')
        end = today.strftime('%Y-%m-%d')
        query = replace_pattern(r'\blast\s+\d+\s+months?\b', f"between {start} and {end}")

    # Last N years
    match = re.search(r'\blast\s+(\d+)\s+years?\b', query, flags=re.IGNORECASE)
    if match:
        n = int(match.group(1))
        start = (today - relativedelta(years=n)).strftime('%Y-%m-%d')
        end = today.strftime('%Y-%m-%d')
        query = replace_pattern(r'\blast\s+\d+\s+years?\b', f"between {start} and {end}")

    # Last month (calendar)
    first_this_month = today.replace(day=1)
    last_day_last_month = first_this_month - timedelta(days=1)
    first_day_last_month = last_day_last_month.replace(day=1)
    query = replace_pattern(
        r'\blast\s+month\b',
        f"between {first_day_last_month.strftime('%Y-%m-%d')} and {last_day_last_month.strftime('%Y-%m-%d')}"
    )

    # This month (calendar)
    last_day_this_month = ((first_this_month + relativedelta(months=1)) - timedelta(days=1))
    query = replace_pattern(
        r'\bthis\s+month\b',
        f"between {first_this_month.strftime('%Y-%m-%d')} and {last_day_this_month.strftime('%Y-%m-%d')}"
    )

    return query
