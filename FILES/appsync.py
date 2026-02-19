import os
import json
import logging
import time
import schedule
import signal
from datetime import datetime
from dotenv import load_dotenv
from datasets import load_dataset
from Ingestion_pipeline import CaselawIngestionPipeline, Config

load_dotenv()

HF_DATASET = "common-pile/caselaw_access_project"
STATE_FILE = "scheduler_state.json"
POLL_INTERVAL_MIN = 120
DAILY_INGEST_TIME = "02:00"
MAX_POLL_RECORDS = 50000

# Graceful shutdown handling
shutdown_requested = False

def signal_handler(signum, frame):
    global shutdown_requested
    logging.info(f"Received signal {signum}. Will shutdown after current operation...")
    shutdown_requested = True

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

def load_state():
    """Load the scheduler state from file."""
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r") as f:
                state = json.load(f)
                logging.info(f"Loaded state: new_data={state.get('new_data', False)}, last_date={state.get('last_processed_date', 'N/A')}")
                return state
        except Exception as e:
            logging.warning(f"Failed to load state: {e}. Starting fresh.")
    
    return {
        "last_processed_date": "1970-01-01T00:00:00Z", 
        "new_data": False,
        "last_poll_time": None,
        "records_checked_last_poll": 0
    }

def save_state(state: dict):
    """Save the scheduler state to file."""
    try:
        with open(STATE_FILE, "w") as f:
            json.dump(state, f, indent=2)
        logging.debug("State saved successfully")
    except Exception as e:
        logging.error(f"Failed to save state: {e}")

def poll_for_new_data():
    """Check for new data in the dataset efficiently."""
    global shutdown_requested
    
    if shutdown_requested:
        return
    
    logging.info("Starting poll for new data...")
    state = load_state()
    last_date = state["last_processed_date"]
    new_date = last_date
    records_checked = 0
    new_records_found = 0
    
    try:
        ds = load_dataset(HF_DATASET, split="train", streaming=True)
        
        # Skip most records to check only recent additions
        # Get ingestion checkpoint to know how much we've processed
        checkpoint_file = "ingestion_checkpoint.json"
        skip_count = 0
        
        if os.path.exists(checkpoint_file):
            try:
                with open(checkpoint_file, "r") as f:
                    checkpoint = json.load(f)
                    skip_count = max(0, checkpoint.get("total_documents_processed", 0) - 10000)
            except:
                pass
        
        if skip_count > 0:
            logging.info(f"Skipping {skip_count:,} already processed records for efficient polling")
            ds = ds.skip(skip_count)
        
        # Check recent records for new data
        for ex in ds:
            if shutdown_requested or records_checked >= MAX_POLL_RECORDS:
                break
                
            records_checked += 1
            added = ex.get("added")
            
            if not added:
                continue
            
            if added > last_date:
                if new_records_found == 0:  # Log first new record
                    logging.info(f"New data detected! First new record: {added}")
                new_records_found += 1
                new_date = max(new_date, added)
        
        # Update state
        if new_date != last_date:
            state["last_processed_date"] = new_date
            state["new_data"] = True
            logging.info(f"Found {new_records_found} new records. Latest timestamp: {new_date}")
        else:
            logging.info(f"No new data found (checked {records_checked:,} records)")
        
        state["last_poll_time"] = datetime.now().isoformat()
        state["records_checked_last_poll"] = records_checked
        save_state(state)
        
    except Exception as e:
        logging.error(f"Error during polling: {e}")
        # Save state even on error
        state["last_poll_time"] = datetime.now().isoformat()
        state["records_checked_last_poll"] = records_checked
        save_state(state)

def ingestion_job():
    """Run ingestion if new data is available."""
    global shutdown_requested
    
    if shutdown_requested:
        return
    
    state = load_state()
    
    if state.get("new_data", False):
        logging.info(f"[{datetime.now()}] New data detected - Starting ingestion...")
        
        try:
            # Initialize your existing pipeline
            config = Config()
            pipeline = CaselawIngestionPipeline(config)
            
            # Setup collection if needed
            pipeline.setup_collection()
            
            # Run the ingestion with your existing pipeline
            pipeline.stream_and_ingest()
            
            # Mark as processed
            state["new_data"] = False
            state["last_ingestion_time"] = datetime.now().isoformat()
            state["last_ingestion_status"] = "success"
            save_state(state)
            
            logging.info("Ingestion completed successfully!")
            
        except Exception as e:
            error_msg = f"Ingestion failed: {e}"
            logging.error(error_msg)
            
            state["last_ingestion_time"] = datetime.now().isoformat()
            state["last_ingestion_status"] = f"failed: {str(e)}"
            save_state(state)
    
    else:
        logging.info(f"[{datetime.now()}] No new data - Skipping ingestion")

def check_ingestion_progress():
    """Show current ingestion progress."""
    checkpoint_file = "ingestion_checkpoint.json"
    if os.path.exists(checkpoint_file):
        try:
            with open(checkpoint_file, "r") as f:
                checkpoint = json.load(f)
                docs = checkpoint.get("total_documents_processed", 0)
                chunks = checkpoint.get("total_chunks_processed", 0)
                logging.info(f"Progress: {docs:,} documents, {chunks:,} chunks processed")
        except:
            logging.info("Could not read ingestion progress")
    else:
        logging.info("No ingestion progress found")

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler("sync_scheduler.log")
        ]
    )
    
    logging.info("Dataset Synchronization Scheduler Started")
    
    # Show initial status
    state = load_state()
    logging.info(f"Startup state: new_data={state.get('new_data', False)}")
    check_ingestion_progress()
    
    # Initial poll on startup
    logging.info("Running initial data poll")
    poll_for_new_data()
    
    # Schedule jobs
    schedule.every(POLL_INTERVAL_MIN).minutes.do(poll_for_new_data)
    schedule.every().day.at(DAILY_INGEST_TIME).do(ingestion_job)
    
    logging.info(f"Scheduler configured:")
    logging.info(f"  - Poll for new data every {POLL_INTERVAL_MIN} minutes")
    logging.info(f"  - Run ingestion daily at {DAILY_INGEST_TIME} (if new data available)")
    logging.info(f"  - Press Ctrl+C for graceful shutdown")
    
    try:
        while not shutdown_requested:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        logging.info("Keyboard interrupt received")
    finally:
        logging.info("Scheduler Shutdown Complete")