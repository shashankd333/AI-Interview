"""
Real-time Interview WebRTC & Streaming API Endpoints
Complete integration with STT, TTS, and WebRTC for ultra-low latency interviews
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException, status, Depends
from pydantic import BaseModel
from typing import Dict, Optional
from uuid import UUID, uuid4
from datetime import datetime
import json
import logging
import asyncio

from app.services.optimized_stt_service import optimized_stt_service
from app.services.optimized_tts_service import optimized_tts_service
from app.services.realtime_interview_clean import RealtimeInterviewHandler
from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/realtime", tags=["realtime-interview"])

# In-memory interview handlers
interview_handlers: Dict[UUID, RealtimeInterviewHandler] = {}


# ============ Request/Response Models ============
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


# ============ REST Endpoints ============
@router.post("/interview/start")
async def start_realtime_interview(request: WebRTCOfferRequest) -> Dict:
    """
    Start a real-time interview session.
    Returns WebRTC offer and greeting audio for client to establish low-latency connection.
    """
    try:
        session_id = uuid4()

        # Create interview handler (manages entire session)
        handler = RealtimeInterviewHandler(
            session_id=session_id,
            stt_service=optimized_stt_service,
            tts_service=optimized_tts_service
        )

        # Initialize (creates WebRTC session internally)
        offer_sdp = await handler.initialize()

        # Generate greeting audio
        greeting_text = "Welcome to the AI Interview. Let's get started!"
        greeting_audio = await handler.generate_greeting_audio(greeting_text)

        interview_handlers[session_id] = handler

        logger.info(f"✓ Real-time interview started: {session_id} for {request.candidate_name}")

        return {
            "session_id": str(session_id),
            "candidate_name": request.candidate_name,
            "webrtc_offer": offer_sdp,
            "greeting_audio_base64": greeting_audio,
            "greeting_text": greeting_text,
            "timestamp": datetime.now().isoformat(),
            "features": {
                "stt": "fast-whisper",
                "tts": "piper",
                "vad": "silero-vad",
                "latency_ms": "<100ms target"
            }
        }

    except Exception as e:
        logger.error(f"Error starting interview: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start interview: {str(e)}"
        )


@router.post("/interview/{session_id}/answer")
async def set_webrtc_answer(session_id: UUID, request: WebRTCAnswerRequest) -> Dict:
    """
    Accept WebRTC answer from client.
    This establishes the bidirectional audio connection.
    """
    try:
        handler = interview_handlers.get(session_id)
        if not handler:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Interview session not found"
            )

        success = await handler.set_webrtc_answer(request.answer)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to establish WebRTC connection"
            )

        logger.info(f"✓ WebRTC connection ready: {session_id}")

        return {
            "session_id": str(session_id),
            "status": "connected",
            "ready_for_questions": True
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error setting answer: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/interview/{session_id}/ask-question")
async def ask_question(session_id: UUID, request: QuestionRequest) -> Dict:
    """
    Ask a question in real-time interview.
    Returns TTS audio as base64 and waits for candidate's response.
    """
    try:
        handler = interview_handlers.get(session_id)
        if not handler:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Interview session not found"
            )

        success, audio_base64 = await handler.ask_question(request.question)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to ask question"
            )

        return {
            "session_id": str(session_id),
            "question": request.question,
            "question_audio_base64": audio_base64,
            "status": "question_asked",
            "listening_for_response": True
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error asking question: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/interview/{session_id}/status")
async def get_interview_status(session_id: UUID) -> Dict:
    """Get real-time interview status and statistics."""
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


@router.post("/interview/{session_id}/end")
async def end_interview(session_id: UUID) -> Dict:
    """End the interview session."""
    try:
        handler = interview_handlers.get(session_id)
        if not handler:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Interview session not found"
            )

        await handler.stop()
        del interview_handlers[session_id]

        logger.info(f"✓ Interview ended: {session_id}")

        return {
            "session_id": str(session_id),
            "status": "ended",
            "timestamp": datetime.now().isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error ending interview: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


# ============ Diagnostic Endpoints ============
@router.get("/stats")
async def get_service_stats() -> Dict:
    """Get statistics about real-time services."""
    return {
        "active_interviews": len(interview_handlers),
        "stt_service": {
            "type": "fast-whisper",
            "model_size": optimized_stt_service.model_size,
            "device": optimized_stt_service.device,
            "compute_type": optimized_stt_service.compute_type,
            "available": optimized_stt_service.whisper_model is not None,
            "vad_enabled": optimized_stt_service.enable_vad,
            "vad_type": "silero-vad" if optimized_stt_service.vad_model else "none"
        },
        "tts_service": {
            "type": "piper",
            "available": optimized_tts_service.is_available(),
            "model_path": optimized_tts_service.model_path,
            "cache_size": len(optimized_tts_service.cache),
            "stream_enabled": settings.TTS_ENABLE_REAL_TIME_SYNTHESIS
        },
        "config": {
            "sample_rate": settings.SAMPLE_RATE,
            "audio_chunk_size_ms": (settings.AUDIO_CHUNK_SIZE * 1000) / settings.SAMPLE_RATE,
            "target_latency_ms": "<100ms"
        }
    }


@router.get("/health")
async def health_check() -> Dict:
    """Health check for real-time services."""
    stt_available = optimized_stt_service.whisper_model is not None
    tts_available = optimized_tts_service.is_available()

    return {
        "status": "healthy" if (stt_available and tts_available) else "degraded",
        "services": {
            "stt_fast_whisper": "✓ available" if stt_available else "✗ unavailable",
            "tts_piper": "✓ available" if tts_available else "✗ unavailable",
            "vad_silero": "✓ enabled" if optimized_stt_service.vad_model else "✗ disabled"
        },
        "active_interviews": len(interview_handlers),
        "timestamp": datetime.now().isoformat()
    }


# ============ WebSocket for Real-time Events ============
@router.websocket("/ws/interview/{session_id}")
async def websocket_interview(websocket: WebSocket, session_id: UUID):
    """
    WebSocket endpoint for real-time interview events.

    Streams:
    - Transcript updates (partial and final)
    - Connection status changes
    - Question events
    - Error messages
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

        # Set up event callbacks
        async def on_transcript_update(transcript: str, is_final: bool):
            await websocket.send_json({
                "type": "transcript",
                "transcript": transcript,
                "is_final": is_final,
                "timestamp": datetime.now().isoformat()
            })

        async def on_answer_complete(transcript: str):
            await websocket.send_json({
                "type": "answer_complete",
                "transcript": transcript,
                "timestamp": datetime.now().isoformat()
            })

        async def on_question_asked(question: str):
            await websocket.send_json({
                "type": "question",
                "question": question,
                "timestamp": datetime.now().isoformat()
            })

        async def on_tts_streaming_complete():
            await websocket.send_json({
                "type": "tts_complete",
                "timestamp": datetime.now().isoformat()
            })

        handler.on_transcript_update = on_transcript_update
        handler.on_answer_complete = on_answer_complete
        handler.on_question_asked = on_question_asked
        handler.on_tts_streaming_complete = on_tts_streaming_complete

        # Keep connection alive
        while handler.is_active:
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30)
                message = json.loads(data)
                logger.debug(f"Received WebSocket message: {message.get('type')}")
            except asyncio.TimeoutError:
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

