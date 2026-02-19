import logging
import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.staticfiles import StaticFiles
from routers.company_routes import router as company_router
from routers.chat_routes import router as chat_router
from workers.change_stream_worker import start_workers
from utils.logger import setup_logger
from utils.config import settings
import os
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"

def create_app() -> FastAPI:

    setup_logger()

    app = FastAPI(title="HomeLead AI", docs_url="/swagger")

    app.mount("/static", StaticFiles(directory="static"), name="static")

    @app.get("/", include_in_schema=False)
    async def index():
        return FileResponse("static/index.html")

    app.include_router(company_router, prefix="/company", tags=["Company"])
    app.include_router(chat_router, prefix="/chat", tags=["Chat"])

    @app.on_event("startup")
    async def on_startup():
        logging.info("Starting up the application...")
        logging.info("Spawning change stream workers...")
        await start_workers()
        logging.info("Background workers started successfully.")

    @app.on_event("shutdown")
    def on_shutdown():
        logging.info("Shutting down the application...")

    return app

app = create_app()

if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=settings.PORT, reload=False)
