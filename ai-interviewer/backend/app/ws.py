from typing import List, Dict, Any
from fastapi import WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
import json
import logging
from uuid import UUID

logger = logging.getLogger(__name__)

class ConnectionManager:
    def __init__(self):
        # Stores active connections, keyed by user_id or session_id
        self.active_connections: Dict[UUID, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, client_id: UUID):
        """
        Establishes a new WebSocket connection and adds it to the manager.
        """
        await websocket.accept()
        if client_id not in self.active_connections:
            self.active_connections[client_id] = []
        self.active_connections[client_id].append(websocket)
        logger.info(f"WebSocket connected for client_id: {client_id}. Total connections for this client: {len(self.active_connections[client_id])}")

    def disconnect(self, websocket: WebSocket, client_id: UUID):
        """
        Removes a disconnected WebSocket from the manager.
        """
        if client_id in self.active_connections:
            try:
                self.active_connections[client_id].remove(websocket)
                if not self.active_connections[client_id]:
                    del self.active_connections[client_id]
                logger.info(f"WebSocket disconnected for client_id: {client_id}. Remaining connections: {len(self.active_connections.get(client_id, []))}")
            except ValueError:
                logger.warning(f"Attempted to remove non-existent websocket for client_id: {client_id}")
        else:
            logger.warning(f"Client_id {client_id} not found in active connections during disconnect.")

    async def send_personal_message(self, message: str, websocket: WebSocket):
        """
        Sends a message to a specific WebSocket connection.
        """
        try:
            await websocket.send_text(message)
        except WebSocketDisconnect:
            logger.warning("Attempted to send message to a disconnected websocket.")
        except Exception as e:
            logger.error(f"Error sending personal message: {e}")

    async def broadcast(self, message: str):
        """
        Broadcasts a message to all active WebSocket connections.
        """
        for client_id, websockets in list(self.active_connections.items()):
            for websocket in list(websockets): # Iterate over a copy to allow removal during iteration
                try:
                    await websocket.send_text(message)
                except WebSocketDisconnect:
                    self.disconnect(websocket, client_id) # Clean up disconnected socket
                except Exception as e:
                    logger.error(f"Error broadcasting message to client {client_id}: {e}")

    async def send_message_to_client(self, client_id: UUID, message: Dict[str, Any]):
        """
        Sends a JSON message to all connections associated with a specific client_id.
        """
        if client_id in self.active_connections:
            message_str = json.dumps(jsonable_encoder(message))
            for websocket in list(self.active_connections[client_id]):
                try:
                    await websocket.send_text(message_str)
                except WebSocketDisconnect:
                    self.disconnect(websocket, client_id)
                except Exception as e:
                    logger.error(f"Error sending message to client {client_id}: {e}")
        else:
            logger.warning(f"No active WebSocket connections found for client_id: {client_id}")

manager = ConnectionManager()
