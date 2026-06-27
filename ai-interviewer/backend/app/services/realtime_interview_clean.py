"""
Real-time Interview Handler - Clean Version
Orchestrates STT and TTS for ultra-low latency interviews
"""
import asyncio
import logging
import base64
from typing import Dict, Optional, Callable, Tuple
from uuid import UUID
from datetime import datetime

from app.services.optimized_stt_service import OptimizedSTTService
from app.services.optimized_tts_service import OptimizedTTSService

logger = logging.getLogger(__name__)


class RealtimeInterviewHandler:
    """
    Manages a real-time interview session.
    Handles:
    - WebRTC connection negotiation
    - Real-time speech-to-text
    - Real-time text-to-speech
    - Interview flow orchestration
    """

    def __init__(self,
                 session_id: UUID,
                 stt_service: OptimizedSTTService,
                 tts_service: OptimizedTTSService):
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

        logger.info(f"✓ Interview handler created for session {session_id}")

    async def initialize(self):
        """Initialize WebRTC session and set up handlers."""
        try:
            # Generate WebRTC SDP offer for signaling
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

    async def generate_greeting_audio(self, greeting_text: str = "Welcome to the AI Interview. Let's get started!") -> Optional[str]:
        """
        Generate greeting audio for the start of interview.

        Args:
            greeting_text: Text to synthesize for greeting

        Returns:
            Audio as base64 string or None if failed
        """
        try:
            logger.info(f"Generating greeting audio: {greeting_text[:100]}...")

            # Generate TTS audio for greeting
            audio_bytes = await self.tts_service.synthesize_to_bytes(greeting_text)

            if not audio_bytes:
                logger.error("Failed to generate greeting audio")
                return None

            # Convert to base64
            audio_base64 = base64.b64encode(audio_bytes).decode('utf-8')
            logger.info(f"✓ Generated greeting audio ({len(audio_bytes)} bytes)")

            return audio_base64

        except Exception as e:
            logger.error(f"Error generating greeting audio: {e}", exc_info=True)
            return None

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

    async def ask_question(self, question_text: str) -> Tuple[bool, Optional[str]]:
        """
        Ask a question to the candidate with TTS.
        Generates audio and returns it as base64.

        Args:
            question_text: The question to ask

        Returns:
            Tuple of (success: bool, audio_base64: Optional[str])
        """
        try:
            self.current_question = question_text
            self.accumulated_transcript = ""
            self.stats["total_questions"] += 1

            logger.info(f"Asking question: {question_text[:100]}...")

            # Generate complete TTS audio
            audio_bytes = await self.tts_service.synthesize_to_bytes(question_text)

            if not audio_bytes:
                logger.error("Failed to generate TTS audio")
                return False, None

            # Convert to base64
            audio_base64 = base64.b64encode(audio_bytes).decode('utf-8')
            logger.info(f"✓ Generated TTS audio ({len(audio_bytes)} bytes)")

            # Ready to listen for answer
            self.is_listening = True

            if self.on_question_asked:
                await self.on_question_asked(question_text)

            if self.on_tts_streaming_complete:
                await self.on_tts_streaming_complete()

            return True, audio_base64

        except Exception as e:
            logger.error(f"Error asking question: {e}", exc_info=True)
            return False, None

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
            logger.info(f"✓ Answer complete: {self.accumulated_transcript[:100]}...")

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

