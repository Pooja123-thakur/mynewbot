"""FastAPI routes for the chatbot application."""

import uuid
from typing import Dict

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from .response_manager import ResponseManager

router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(fe_websocket: WebSocket, user_id: str = None):
    """
    WebSocket endpoint for real-time chat communication.

    Args:
        websocket: WebSocket connection
        user_id: User identifier (default: generates unique session ID)
    """
    await fe_websocket.accept()

    # Generate unique session ID for anonymous users
    if not user_id:
        user_id = f"session_{uuid.uuid4().hex[:16]}"

    response_manager = ResponseManager(fe_websocket)

    try:
        while True:
            incoming_data = await fe_websocket.receive_json()

            query = incoming_data.get("query", "")
            # Allow client to override user_id if provided in message
            message_user_id = incoming_data.get("user_id", user_id)

            if not query:
                await fe_websocket.send_json(
                    {"type": "error", "content": "Query cannot be empty"}
                )
                continue

            await response_manager.handle_query(query, message_user_id)

    except WebSocketDisconnect:
        print(f"WebSocket disconnected for user: {user_id}")
    except Exception as e:
        print(f"Error in WebSocket connection: {str(e)}")
        await fe_websocket.send_json(
            {"type": "error", "content": f"An error occurred: {str(e)}"}
        )


@router.get("/health")
async def health_check() -> Dict[str, str]:
    """
    Health check endpoint.

    Returns:
        Status dictionary
    """
    return {"status": "healthy", "service": "Schengen Visa RAG Chatbot"}


@router.get("/")
async def root() -> Dict[str, str]:
    """
    Root endpoint.

    Returns:
        Welcome message
    """
    return {
        "message": "Schengen Visa RAG Chatbot API",
        "websocket": "/ws?user_id=<your_user_id>",
        "health": "/health",
    }
