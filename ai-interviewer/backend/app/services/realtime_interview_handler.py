"""
Real-time Interview Handler
Orchestrates STT and TTS for ultra-low latency interviews
"""
import asyncio
import logging
from typing import Dict, Optional, Callable
from uuid import UUID
from datetime import datetime

from app.services.optimized_stt_service import OptimizedSTTService
from app.services.optimized_tts_service import OptimizedTTSService

logger = logging.getLogger(__name__)


class RealtimeInterviewHandler:
    """
    Manages a real-time interview session with WebRTC audio streaming.
    Handles:
    - WebRTC connection negotiation
    - Real-time speech-to-text
    - Real-time text-to-speech
    - Interview flow orchestration
    """

    def __init__(self,
                 session_id: UUID,
                 stt_service: OptimizedSTTService,
                 tts_service: OptimizedTTSService,
                 webrtc_service: Optional[object] = None):
        """Initialize interview handler."""
        self.session_id = session_id
        self.stt_service = stt_service
        self.tts_service = tts_service

        # Session state
        self.is_active = False
        self.is_listening = False
        self.start_time: Optional[datetime] = None
        self.current_question: Optional[str] = None
        self.accumulated_transcript: str = ""

        # Callbacks for interview events
        self.on_transcript_update: Optional[Callable] = None
        self.on_answer_complete: Optional[Callable] = None
        self.on_question_asked: Optional[Callable] = None
        self.on_tts_streaming_complete: Optional[Callable] = None

        # Statistics
        self.stats = {
            "total_questions": 0,
            "total_input_bytes": 0,
            "transcriptions": [],
            "latency_measurements": []
        }

        logger.info(f"Interview handler created for session {session_id}")

    async def initialize(self):
        """Initialize WebRTC session and set up handlers."""
        try:
            # Generate WebRTC SDP offer for signaling
            import uuid as uuid_lib
            session_id_str = str(self.session_id).replace('-', '')[:20]

            # Basic SDP offer for audio-only connection
            offer_sdp = f"""v=0
o=- {session_id_str} 2 IN IP4 127.0.0.1
s=AI Interview
t=0 0
a=group:BUNDLE 0
a=msid-semantic: WMS
m=audio 9 UDP/TLS/RTP/SAVPF 111
c=IN IP4 127.0.0.1
a=rtcp:9 IN IP4 127.0.0.1
a=ice-ufrag:AIInt
a=ice-pwd:AIInterview123456789
a=fingerprint:sha-256 00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00
a=setup:actpass
a=mid:0
a=sendrecv
a=rtcp-mux
a=rtpmap:111 opus/48000/2
a=fmtp:111 minptime=10;useinbandfec=1"""

            self.is_active = True
            self.start_time = datetime.now()
            self.stt_service.start_session(self.session_id)

            logger.info(f"✓ Interview session initialized: {self.session_id}")

            return {
                "type": "offer",
                "sdp": offer_sdp
            }

        except Exception as e:
            logger.error(f"Error initializing interview: {e}", exc_info=True)
            raise

    async def set_webrtc_answer(self, answer: Dict) -> bool:
        """Set WebRTC remote answer from client."""
        try:
            sdp = answer.get("sdp")
            if not sdp:
                logger.error("No SDP in answer")
                return False

            self.is_active = True
            logger.info(f"✓ WebRTC connection established: {self.session_id}")
            return True

        except Exception as e:
            logger.error(f"Error setting answer: {e}", exc_info=True)
            return False

    async def ask_question(self, question_text: str) -> bool:
        """
        Ask a question to the candidate with TTS streaming.

        Args:
            question_text: The question to ask

        Returns:
            True if successful, False otherwise
        """
        try:
            self.current_question = question_text
            self.accumulated_transcript = ""
            self.stats["total_questions"] += 1

            logger.info(f"Asking question: {question_text[:100]}...")

            # Generate TTS audio in chunks
            chunk_count = 0
            async for audio_chunk in self.tts_service.synthesize_streaming(question_text):
                if not self.is_active:
                    break

                # In production, would stream via WebRTC here
                chunk_count += 1
                await asyncio.sleep(0.01)  # Small delay for natural playback

            logger.info(f"Generated {chunk_count} TTS chunks for question")

            # Ready to listen for answer
            self.is_listening = True

            if self.on_question_asked:
                await self.on_question_asked(question_text)

            if self.on_tts_streaming_complete:
                await self.on_tts_streaming_complete()

            return True

        except Exception as e:
            logger.error(f"Error asking question: {e}", exc_info=True)
            return False

    async def _handle_audio_chunk(self, audio_bytes: bytes):
        """Handle incoming audio chunk from client."""
        try:
            if not self.is_listening:
                return

            # Process with STT
            transcription, is_final = await self.stt_service.process_audio_chunk(
                self.session_id,
                audio_bytes
            )

            if transcription:
                self.accumulated_transcript = transcription
                logger.debug(f"Transcription: {transcription}")

                if self.on_transcript_update:
                    await self.on_transcript_update(transcription, is_final)

                # If final, mark as complete
                if is_final:
                    await self._answer_complete()

        except Exception as e:
            logger.error(f"Error handling audio chunk: {e}", exc_info=True)

    async def _answer_complete(self):
        """Handle when candidate's answer is complete."""
        try:
            self.is_listening = False
            logger.info(f"Answer complete: {self.accumulated_transcript[:100]}...")

            if self.on_answer_complete:
                await self.on_answer_complete(self.accumulated_transcript)

        except Exception as e:
            logger.error(f"Error in answer complete: {e}", exc_info=True)

    async def stop(self):
        """Stop the interview session."""
        try:
            self.is_active = False
            self.is_listening = False

            self.stt_service.end_session(self.session_id)

            duration = (datetime.now() - self.start_time).total_seconds() if self.start_time else 0
            logger.info(f"✓ Interview session stopped. Duration: {duration:.1f}s")

        except Exception as e:
            logger.error(f"Error stopping interview: {e}", exc_info=True)

    def get_status(self) -> Dict:
        """Get current interview status."""
        return {
            "session_id": str(self.session_id),
            "is_active": self.is_active,
            "is_listening": self.is_listening,
            "current_question": self.current_question,
            "accumulated_transcript": self.accumulated_transcript,
            "stats": self.stats,
            "stt_stats": self.stt_service.get_session_stats(self.session_id)
        }


class RealtimeInterviewManager:
    """Manages multiple real-time interview sessions."""

    def __init__(self, webrtc_service: WebRTCService,
                 stt_service: OptimizedSTTService,
                 tts_service: OptimizedTTSService):
        """Initialize manager."""
        self.webrtc_service = webrtc_service
        self.stt_service = stt_service
        self.tts_service = tts_service
        self.interviews: Dict[UUID, RealtimeInterviewHandler] = {}
        logger.info("Realtime Interview Manager initialized")

    async def create_interview(self, session_id: UUID) -> Dict:
        """Create a new interview session."""
        try:
            handler = RealtimeInterviewHandler(
                session_id,
                self.webrtc_service,
                self.stt_service,
                self.tts_service
            )

            offer = await handler.initialize()
            self.interviews[session_id] = handler

            logger.info(f"Created interview session: {session_id}")
            return offer

        except Exception as e:
            logger.error(f"Error creating interview: {e}", exc_info=True)
            raise

    async def get_interview(self, session_id: UUID) -> Optional[RealtimeInterviewHandler]:
        """Get interview handler by session ID."""
        return self.interviews.get(session_id)

    async def close_interview(self, session_id: UUID):
        """Close an interview session."""
        if session_id in self.interviews:
            await self.interviews[session_id].stop()
            del self.interviews[session_id]
            logger.info(f"Closed interview: {session_id}")

    def get_status(self) -> Dict:
        """Get status of all interviews."""
        return {
            "total_active": len(self.interviews),
            "interviews": {
                str(sid): handler.get_status()
                for sid, handler in self.interviews.items()
            }
        }


# Global singleton
realtime_interview_manager = RealtimeInterviewManager(
    webrtc_service=None,  # Will be injected
    stt_service=None,      # Will be injected
    tts_service=None       # Will be injected
)








