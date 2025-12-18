"""FastAPI application entry point."""

import asyncio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from src.routes import router
from src.service_manager import get_service_manager
from src.chat.conversation_manager import ConversationManager
from src.utils.log_helper import logger

# Create FastAPI app
app = FastAPI(
    title="Schengen Visa RAG Chatbot",
    description="RAG-based chatbot for Schengen visa information",
    version="1.0.0",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def cleanup_old_conversations_task():
    """Background task to cleanup old conversation files daily."""
    while True:
        try:
            await asyncio.sleep(24 * 60 * 60)  # Run once per day
            conversation_manager = ConversationManager()
            deleted = conversation_manager.cleanup_old_conversations(days=7)
            logger.info(f"Cleaned up {deleted} old conversation files")
        except Exception as e:
            logger.error(f"Error in cleanup task: {e}")


@app.on_event("startup")
async def startup_event():
    """Initialize heavy services at application startup."""
    logger.info("Starting application - initializing services...")
    # This will initialize all heavy models (embedding, reranker, LLM) once
    get_service_manager()
    logger.info("Application startup complete - ready to accept connections")

    # Start background cleanup task
    asyncio.create_task(cleanup_old_conversations_task())
    logger.info("Started background cleanup task (runs daily)")


# Include routes
app.include_router(router)


def start():
    """Start the FastAPI application."""
    uvicorn.run(
        "src.main:app", host="0.0.0.0", port=8000, reload=True, log_level="info"
    )


if __name__ == "__main__":
    start()
