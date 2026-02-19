import os
import json
import logging
import time
import schedule
from datetime import datetime
from dotenv import load_dotenv
from datasets import load_dataset
from Ingestion_pipeline import stream_and_ingest

load_dotenv()
HF_DATASET         = "common-pile/caselaw_access_project"
STATE_FILE         = "scheduler_state.json"
POLL_INTERVAL_MIN  = 60    
DAILY_INGEST_TIME  = "02:00"

def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            return json.load(f)
    return {"last_processed_date": "1970-01-01T00:00:00Z", "new_data": False}

def save_state(state: dict):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)

def poll_for_new_data():
    state = load_state()
    last_date = state["last_processed_date"]
    new_date = last_date

    ds = load_dataset(HF_DATASET, split="train", streaming=True)
    for i, ex in enumerate(ds):
        if i >= 6919240:
            break
        added = ex.get("added")
        if not added:
            continue

        if added > last_date:
            logging.info(f"[{datetime.now()}] New 'added' found: {added}")
            new_date = max(new_date, added)

    if new_date != last_date:
        state["last_processed_date"] = new_date
        state["new_data"] = True
        save_state(state)
        logging.info(f"State updated: new data since {new_date}")
    else:
        logging.info(f"[{datetime.now()}] No new data detected")

def ingestion_job():
    state = load_state()
    if state.get("new_data", False):
        logging.info(f"[{datetime.now()}] Running ingestion…")
        stream_and_ingest(batch_size=150, max_docs=2000)
        state["new_data"] = False
        save_state(state)
        logging.info("Ingestion complete; flag reset")
    else:
        logging.info(f"[{datetime.now()}] Skipping ingestion; no new data")

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s"
    )

    logging.info("Initial data poll on startup")
    poll_for_new_data()

    schedule.every(POLL_INTERVAL_MIN).minutes.do(poll_for_new_data)

    schedule.every().day.at(DAILY_INGEST_TIME).do(ingestion_job)

    logging.info(
        f"Scheduler running: poll every {POLL_INTERVAL_MIN}m; ingest daily at {DAILY_INGEST_TIME}"
    )
    try:
        while True:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        logging.info("Scheduler stopped by user")
