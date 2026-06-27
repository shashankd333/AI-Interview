import json
import logging
import asyncio
import os
import base64
from typing import Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.ws import manager
from app.db.session import get_db
from app.models.user import User
from app.models.candidate import Candidate as CandidateModel
from app.services.auth_service import auth_service # Use auth_service for WS auth
from app.core.exceptions import AuthError, NotFoundException
from app.services.interview_service import interview_service
from app.services.realtime_transcript_service import realtime_transcript_service # New import
from app.services.ai_agent_service import ai_agent_service
from app.schemas.interview_agent.websocket_messages import ( # New imports
    WebSocketControlMessage,
    WebSocketTranscriptMessage,
    WebSocketErrorMessage,
    WebSocketStatusMessage,
    WebSocketAIQuestionMessage,
    WebSocketEvaluationMessage,
    WebSocketAIAudioStartMessage,
    WebSocketAIAudioChunkMessage,
    WebSocketAIAudioEndMessage,
)

logger = logging.getLogger(__name__)
router = APIRouter()


async def _stream_question_audio(interview_id: UUID, question_audio_url: Optional[str]) -> None:
    """Stream audio file bytes to client as base64 chunks for low-latency playback in UI."""
    if not question_audio_url:
        return

    relative_path = question_audio_url.lstrip("/")
    audio_path = os.path.join(os.getcwd(), relative_path)
    if not os.path.exists(audio_path):
        logger.warning(f"Question audio file not found for streaming: {audio_path}")
        return

    stream_id = str(uuid4())
    await manager.send_message_to_client(
        interview_id,
        WebSocketAIAudioStartMessage(interview_id=interview_id, stream_id=stream_id).model_dump(),
    )

    chunk_size = 32 * 1024
    chunk_index = 0
    with open(audio_path, "rb") as audio_file:
        while True:
            chunk = audio_file.read(chunk_size)
            if not chunk:
                break
            await manager.send_message_to_client(
                interview_id,
                WebSocketAIAudioChunkMessage(
                    interview_id=interview_id,
                    stream_id=stream_id,
                    chunk_index=chunk_index,
                    audio_base64=base64.b64encode(chunk).decode("ascii"),
                ).model_dump(),
            )
            chunk_index += 1

    await manager.send_message_to_client(
        interview_id,
        WebSocketAIAudioEndMessage(interview_id=interview_id, stream_id=stream_id).model_dump(),
    )


async def _stream_question_audio_base64(interview_id: UUID, audio_base64: Optional[str]) -> None:
    """Stream in-memory WAV payload as a single chunk for dynamic/no-file mode."""
    if not audio_base64:
        return

    stream_id = str(uuid4())
    await manager.send_message_to_client(
        interview_id,
        WebSocketAIAudioStartMessage(interview_id=interview_id, stream_id=stream_id).model_dump(),
    )
    await manager.send_message_to_client(
        interview_id,
        WebSocketAIAudioChunkMessage(
            interview_id=interview_id,
            stream_id=stream_id,
            chunk_index=0,
            audio_base64=audio_base64,
        ).model_dump(),
    )
    await manager.send_message_to_client(
        interview_id,
        WebSocketAIAudioEndMessage(interview_id=interview_id, stream_id=stream_id).model_dump(),
    )

@router.websocket("/interview/{interview_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    interview_id: UUID,
    # Authenticate via query parameter token
    token: str = Query(..., description="JWT token for authentication"),
    db: AsyncSession = Depends(get_db) # Inject DB session for auth/validation
):
    """
    WebSocket endpoint for real-time interview communication, including STT.
    Clients can connect to this endpoint to send audio chunks and receive
    real-time transcripts and AI responses.
    """
    current_user: Optional[User] = None
    try:
        # Authenticate the user using the provided token
        current_user = await auth_service.get_current_user(db, token)
        if not current_user:
            raise AuthError("Authentication failed for WebSocket.")

        # Validate interview_id and user authorization
        interview = await interview_service.get_interview(db, interview_id=interview_id)
        if not interview:
            raise NotFoundException(detail="Interview not found.")
        
        candidate_result = await db.execute(select(CandidateModel).where(CandidateModel.id == interview.candidate_id))
        interview_candidate = candidate_result.scalar_one_or_none()
        is_candidate_owner = bool(
            interview_candidate
            and current_user.email
            and interview_candidate.email
            and current_user.email.lower() == interview_candidate.email.lower()
        )

        # Allow creator/interviewer/admin/superuser and candidate owner.
        if not (
            current_user.is_superuser
            or current_user.id == interview.creator_id
            or current_user.id == interview.interviewer_id
            or is_candidate_owner
        ):
            raise AuthError("User not authorized to access this interview's WebSocket.")

    except (AuthError, NotFoundException) as e:
        logger.warning(f"WebSocket authentication/authorization failed for interview {interview_id}: {e.detail}")
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason=e.detail)
        return
    except Exception as e:
        logger.error(f"Unexpected error during WebSocket handshake for interview {interview_id}: {e}", exc_info=True)
        await websocket.close(code=status.WS_1011_INTERNAL_ERROR, reason="Internal server error during authentication.")
        return

    client_id = interview_id # Using interview_id as the client identifier for this session
    await manager.connect(websocket, client_id)
    logger.info(f"Client {current_user.id} connected to WebSocket for interview {interview_id}")

    # Send a status message upon successful connection
    await manager.send_personal_message(
        WebSocketStatusMessage(interview_id=interview_id, status="connected", detail="Successfully connected to interview WebSocket.").model_dump_json(),
        websocket
    )

    try:
        while True:
            message = await websocket.receive() # Can be {'type': 'websocket.receive', 'text': '...', 'bytes': '...'}

            if message.get("type") == "websocket.receive":
                if "text" in message:
                    data = message["text"]
                    try:
                        control_message = WebSocketControlMessage.model_validate_json(data)
                        logger.debug(f"Received control message for {interview_id}: {control_message.type}")

                        if control_message.type == "start_transcription":
                            realtime_transcript_service.start_session(interview_id)
                            # Optionally, prime the LLM with initial context if provided
                            # ai_agent_service.set_llm_initial_context(interview_id, control_message.initial_prompt)
                            await manager.send_personal_message(
                                WebSocketStatusMessage(interview_id=interview_id, status="transcribing", detail="Transcription started.").model_dump_json(),
                                websocket
                            )
                        elif control_message.type == "start_interview":
                            try:
                                start_result = None
                                if not ai_agent_service.interview_state_manager.get_interview_context(interview_id):
                                    start_result = await ai_agent_service.start_ai_interview(
                                        db=db,
                                        interview_id=interview.id,
                                        candidate_id=interview.candidate_id,
                                        creator_id=interview.creator_id,
                                        interview_topic=interview.title or interview.description or "technical interview",
                                        interview_type=interview.interview_type,
                                        target_difficulty=3,
                                    )

                                if start_result:
                                    await manager.send_message_to_client(
                                        interview_id,
                                        WebSocketAIQuestionMessage(
                                            interview_id=interview_id,
                                            question_text=start_result.get("question_text", ""),
                                            question_audio_url=start_result.get("question_audio_url"),
                                            interview_completed=start_result.get("interview_completed", False),
                                        ).model_dump(),
                                    )
                                    await _stream_question_audio_base64(interview_id, start_result.get("question_audio_base64"))
                                    if not start_result.get("question_audio_base64"):
                                        await _stream_question_audio(interview_id, start_result.get("question_audio_url"))
                                else:
                                    context = ai_agent_service.interview_state_manager.get_interview_context(interview_id)
                                    if context and context.questions_asked:
                                        current_question = context.questions_asked[-1]
                                        await manager.send_message_to_client(
                                            interview_id,
                                            WebSocketAIQuestionMessage(
                                                interview_id=interview_id,
                                                question_text=current_question.text,
                                                question_audio_url=None,
                                                interview_completed=context.interview_completed,
                                            ).model_dump(),
                                        )

                                await manager.send_personal_message(
                                    WebSocketStatusMessage(interview_id=interview_id, status="started", detail="Interview session started.").model_dump_json(),
                                    websocket,
                                )
                            except Exception as exc:
                                await manager.send_personal_message(
                                    WebSocketErrorMessage(
                                        interview_id=interview_id,
                                        message=f"Failed to start interview session: {exc}",
                                        code=500,
                                    ).model_dump_json(),
                                    websocket,
                                )
                        elif control_message.type == "stop_transcription":
                            realtime_transcript_service.end_session(interview_id)
                            await manager.send_personal_message(
                                WebSocketStatusMessage(interview_id=interview_id, status="stopped", detail="Transcription stopped.").model_dump_json(),
                                websocket
                            )
                        elif control_message.type == "stop_interview":
                            realtime_transcript_service.end_session(interview_id)
                            ai_agent_service.interview_state_manager.end_interview_session(interview_id)
                            await manager.send_personal_message(
                                WebSocketStatusMessage(interview_id=interview_id, status="interview_stopped", detail="Interview session stopped.").model_dump_json(),
                                websocket,
                            )
                        elif control_message.type == "reset_transcription":
                            realtime_transcript_service.end_session(interview_id)
                            realtime_transcript_service.start_session(interview_id)
                            await manager.send_personal_message(
                                WebSocketStatusMessage(interview_id=interview_id, status="reset", detail="Transcription reset.").model_dump_json(),
                                websocket
                            )
                        elif control_message.type == "ping":
                            await manager.send_personal_message(json.dumps({"type": "pong"}), websocket)

                    except Exception as e:
                        logger.warning(f"Invalid control message from {interview_id}: {data} - {e}")
                        await manager.send_personal_message(
                            WebSocketErrorMessage(interview_id=interview_id, message=f"Invalid control message: {e}", code=400).model_dump_json(),
                            websocket
                        )
                elif "bytes" in message:
                    audio_chunk = message["bytes"]
                    if not audio_chunk:
                        continue # Ignore empty audio chunks

                    partial_transcript, final_transcript = await realtime_transcript_service.process_audio_chunk(interview_id, audio_chunk)
                    
                    if partial_transcript:
                        await manager.send_message_to_client(
                            interview_id,
                            WebSocketTranscriptMessage(
                                interview_id=interview_id,
                                partial_transcript=partial_transcript,
                                is_final=False,
                                timestamp=asyncio.get_event_loop().time()
                            ).model_dump() # Use model_dump for dict, then json.dumps in manager
                        )
                    
                    if final_transcript:
                        await manager.send_message_to_client(
                            interview_id,
                            WebSocketTranscriptMessage(
                                interview_id=interview_id,
                                final_transcript=final_transcript,
                                is_final=True,
                                timestamp=asyncio.get_event_loop().time()
                            ).model_dump()
                        )

                        try:
                            live_result = await ai_agent_service.process_candidate_transcript_live(
                                db,
                                interview_id,
                                final_transcript,
                            )

                            await manager.send_message_to_client(
                                interview_id,
                                WebSocketEvaluationMessage(
                                    interview_id=interview_id,
                                    transcript=live_result.get("transcript", final_transcript),
                                    evaluation=live_result.get("evaluation", {}),
                                    interview_completed=live_result.get("interview_completed", False),
                                ).model_dump(),
                            )

                            if live_result.get("next_question_text"):
                                await manager.send_message_to_client(
                                    interview_id,
                                    WebSocketAIQuestionMessage(
                                        interview_id=interview_id,
                                        question_text=live_result.get("next_question_text"),
                                        question_audio_url=live_result.get("next_question_audio_url"),
                                        interview_completed=live_result.get("interview_completed", False),
                                    ).model_dump(),
                                )
                                await _stream_question_audio_base64(interview_id, live_result.get("next_question_audio_base64"))
                                if not live_result.get("next_question_audio_base64"):
                                    await _stream_question_audio(interview_id, live_result.get("next_question_audio_url"))
                        except Exception as exc:
                            await manager.send_message_to_client(
                                interview_id,
                                WebSocketErrorMessage(
                                    interview_id=interview_id,
                                    message=f"Real-time interview processing failed: {exc}",
                                    code=500,
                                ).model_dump(),
                            )

    except WebSocketDisconnect:
        manager.disconnect(websocket, client_id)
        logger.info(f"Client {current_user.id} disconnected from WebSocket for interview {interview_id}")
    except Exception as e:
        logger.error(f"WebSocket error for client {current_user.id} (interview {interview_id}): {e}", exc_info=True)
        manager.disconnect(websocket, client_id)
        await websocket.close(code=status.WS_1011_INTERNAL_ERROR, reason="Internal server error during WebSocket communication.")
