"""
Real-time Interview WebRTC API Endpoints
Handles WebRTC signaling and real-time interview interaction
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException, status
from pydantic import BaseModel
from typing import Dict, Optional
from uuid import UUID, uuid4
from datetime import datetime
import json
import logging
import asyncio

from app.services.webrtc_service import webrtc_service
from app.services.optimized_stt_service import optimized_stt_service
from app.services.optimized_tts_service import optimized_tts_service
from app.services.realtime_interview_handler import RealtimeInterviewHandler
from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/realtime", tags=["realtime"])

# In-memory interview handlers - in production, use Redis
interview_handlers: Dict[UUID, RealtimeInterviewHandler] = {}


# Request/Response Models
class WebRTCOfferRequest(BaseModel):
    """Request to initiate WebRTC connection."""
    candidate_name: str


class WebRTCAnswerRequest(BaseModel):
    """Client's WebRTC answer."""
    session_id: UUID
    answer: Dict


class QuestionRequest(BaseModel):
    """Request to ask a question."""
    session_id: UUID
    question: str


class AnswerSubmitRequest(BaseModel):
    """Candidate submits their answer."""
    session_id: UUID
    transcript: str


# REST Endpoints
@router.post("/offer")
async def create_webrtc_offer(request: WebRTCOfferRequest) -> Dict:
    """
    Initiate WebRTC connection for real-time interview.

    Returns WebRTC offer that client should answer with SDP.
    """
    try:
        session_id = uuid4()

        # Create WebRTC session
        webrtc_session = await webrtc_service.create_session(session_id)

        # Create interview handler
        handler = RealtimeInterviewHandler(
            session_id,
            webrtc_service,
            optimized_stt_service,
            optimized_tts_service
        )

        # Initialize and get offer
        offer = await handler.initialize()
        interview_handlers[session_id] = handler

        logger.info(f"Created WebRTC offer for {request.candidate_name}: {session_id}")

        return {
            "session_id": str(session_id),
            "candidate_name": request.candidate_name,
            "offer": offer,
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Error creating offer: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create WebRTC offer: {str(e)}"
        )


@router.post("/answer")
async def set_webrtc_answer(request: WebRTCAnswerRequest) -> Dict:
    """
    Accept WebRTC answer from client.

    Args:
        session_id: Interview session ID
        answer: WebRTC answer with SDP

    Returns:
        Success status and interview configuration
    """
    try:
        handler = interview_handlers.get(request.session_id)
        if not handler:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Interview session not found"
            )

        success = await handler.set_answer(request.answer)

        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to set WebRTC answer"
            )

        logger.info(f"WebRTC answer accepted for session {request.session_id}")

        return {
            "session_id": str(request.session_id),
            "status": "connected",
            "ready_for_interview": True
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error setting answer: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/ask-question")
async def ask_question(request: QuestionRequest) -> Dict:
    """
    Ask a question in real-time interview.

    Streams audio via WebRTC and waits for candidate's response.
    """
    try:
        handler = interview_handlers.get(request.session_id)
        if not handler:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Interview session not found"
            )

        success = await handler.ask_question(request.question)

        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to ask question"
            )

        return {
            "session_id": str(request.session_id),
            "question": request.question,
            "status": "question_asked",
            "listening": True
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error asking question: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/submit-answer")
async def submit_answer(request: AnswerSubmitRequest) -> Dict:
    """
    Submit candidate's answer (manual override).

    Normally transcription happens automatically via WebRTC audio,
    but this allows manual submission.
    """
    try:
        handler = interview_handlers.get(request.session_id)
        if not handler:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Interview session not found"
            )

        # Process the answer through the interview flow
        handler.accumulated_transcript = request.transcript
        await handler._answer_complete()

        return {
            "session_id": str(request.session_id),
            "transcript": request.transcript,
            "status": "answer_received"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error submitting answer: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/status/{session_id}")
async def get_interview_status(session_id: UUID) -> Dict:
    """Get current interview status and statistics."""
    try:
        handler = interview_handlers.get(session_id)
        if not handler:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Interview session not found"
            )

        return handler.get_status()

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting status: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/stop/{session_id}")
async def stop_interview(session_id: UUID) -> Dict:
    """Stop the interview session."""
    try:
        handler = interview_handlers.get(session_id)
        if not handler:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Interview session not found"
            )

        await handler.stop()
        del interview_handlers[session_id]

        logger.info(f"Interview stopped: {session_id}")

        return {
            "session_id": str(session_id),
            "status": "stopped"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error stopping interview: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/stats")
async def get_service_stats() -> Dict:
    """Get statistics about all real-time services."""
    return {
        "webrtc_sessions": webrtc_service.get_stats(),
        "active_interviews": len(interview_handlers),
        "tts_service": optimized_tts_service.get_stats(),
        "stt_service": {
            "model_size": optimized_stt_service.model_size,
            "device": optimized_stt_service.device,
            "compute_type": optimized_stt_service.compute_type,
            "available": optimized_stt_service.whisper_model is not None,
            "vad_enabled": optimized_stt_service.enable_vad
        }
    }


@router.get("/health")
async def health_check() -> Dict:
    """Health check for real-time services."""
    return {
        "status": "healthy",
        "services": {
            "webrtc": "available" if settings.ENABLE_WEBRTC else "disabled",
            "stt": "available" if optimized_stt_service.whisper_model else "unavailable",
            "tts": "available" if optimized_tts_service.is_available() else "unavailable"
        },
        "active_interviews": len(interview_handlers)
    }


# WebSocket Endpoint for Event Streaming
@router.websocket("/ws/{session_id}")
async def websocket_interview(websocket: WebSocket, session_id: UUID):
    """
    WebSocket endpoint for real-time interview events.

    Streams:
    - Transcript updates (partial and final)
    - Connection status changes
    - Error events
    """
    try:
        await websocket.accept()

        handler = interview_handlers.get(session_id)
        if not handler:
            await websocket.send_json({
                "type": "error",
                "message": "Interview session not found"
            })
            await websocket.close()
            return

        logger.info(f"WebSocket connected for interview {session_id}")

        # Set up event handlers
        async def on_transcript_update(transcript: str, is_final: bool):
            await websocket.send_json({
                "type": "transcript_update",
                "transcript": transcript,
                "is_final": is_final
            })

        async def on_answer_complete(transcript: str):
            await websocket.send_json({
                "type": "answer_complete",
                "transcript": transcript
            })

        async def on_question_asked(question: str):
            await websocket.send_json({
                "type": "question_asked",
                "question": question
            })

        async def on_tts_streaming_complete():
            await websocket.send_json({
                "type": "tts_complete"
            })

        handler.on_transcript_update = on_transcript_update
        handler.on_answer_complete = on_answer_complete
        handler.on_question_asked = on_question_asked
        handler.on_tts_streaming_complete = on_tts_streaming_complete

        # Keep connection alive
        while handler.is_active:
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30)
                # Process any client messages if needed
                message = json.loads(data)
                logger.debug(f"Received WebSocket message: {message}")
            except asyncio.TimeoutError:
                # Timeout is normal, just continue
                pass
            except WebSocketDisconnect:
                logger.info(f"WebSocket disconnected for interview {session_id}")
                break
            except Exception as e:
                logger.error(f"WebSocket error: {e}")
                break

        await websocket.close()

    except Exception as e:
        logger.error(f"WebSocket connection error: {e}", exc_info=True)
        try:
            await websocket.close()
        except:
            pass






