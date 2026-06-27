"""
WebRTC Service for Ultra-Low Latency Real-time Audio (Simplified Version)
This version works without requiring python-av
"""
import asyncio
import logging
from typing import Dict, Optional, Callable
from uuid import UUID
import json

logger = logging.getLogger(__name__)


class WebRTCSession:
    """Lightweight WebRTC session manager."""

    def __init__(self, session_id: UUID):
        self.session_id = session_id
        self.is_connected = False
        self.offer_sdp = None
        self.answer_sdp = None

        # Callbacks
        self.on_audio_chunk: Optional[Callable] = None
        self.on_connection_state_change: Optional[Callable] = None
        self.on_ice_candidate: Optional[Callable] = None

        logger.info(f"✓ WebRTC Session created: {session_id}")

    async def initialize(self) -> Dict:
        """
        Initialize WebRTC session (SDP generation without aiortc).
        Returns a basic offer that client can use.
        """
        try:
            # Generate a basic SDP offer for audio-only connection
            # In production, you would use aiortc for proper signaling
            self.offer_sdp = self._generate_basic_sdp_offer()

            logger.info(f"✓ WebRTC Session initialized: {self.session_id}")
            return {
                "type": "offer",
                "sdp": self.offer_sdp
            }
        except Exception as e:
            logger.error(f"Error initializing WebRTC: {e}", exc_info=True)
            raise

    def _generate_basic_sdp_offer(self) -> str:
        """Generate a basic SDP offer for audio streaming."""
        import uuid
        session_id = str(uuid.uuid4()).replace('-', '')[:20]

        sdp = f"""v=0
o=- {session_id} 2 IN IP4 127.0.0.1
s=AI Interview Session
t=0 0
a=group:BUNDLE 0
a=msid-semantic: WMS stream
m=audio 9 UDP/TLS/RTP/SAVPF 111 63 103 104 9 0 8 106 105 13 110 112 113 114
c=IN IP4 127.0.0.1
a=rtcp:9 IN IP4 127.0.0.1
a=ice-ufrag:AI1234567890
a=ice-pwd:AIInterview1234567890abcdefghijk123
a=fingerprint:sha-256 00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00
a=setup:actpass
a=mid:0
a=extmap:1 urn:ietf:params:rtp-hdrext:ssrc-audio-level
a=extmap:2 http://www.webrtc.org/experiments/rtp-hdrext/abs-send-time
a=extmap:3 http://www.ietf.org/id/draft-holmer-rmcat-transport-wide-cc-extensions-01
a=extmap:4 urn:ietf:params:rtp-hdrext:sdes:mid
a=sendrecv
a=rtcp-mux
a=rtpmap:111 opus/48000/2
a=rtcp-fb:111 transport-cc
a=fmtp:111 minptime=10;useinbandfec=1
a=rtpmap:63 red/48000/2
a=fmtp:63 111/111
a=rtpmap:103 ISAC/16000
a=rtpmap:104 ISAC/32000
a=rtpmap:9 G722/8000
a=rtpmap:0 PCMU/8000
a=rtpmap:8 PCMA/8000
a=rtpmap:106 CN/32000
a=rtpmap:105 CN/16000
a=rtpmap:13 CN/8000
a=rtpmap:110 telephone-event/48000
a=rtpmap:112 telephone-event/32000
a=rtpmap:113 telephone-event/16000
a=rtpmap:114 telephone-event/8000
a=ssrc:1234567890 cname:AIInterviewer
a=ssrc:1234567890 mslabel:stream
a=ssrc:1234567890 label:audio"""

        return sdp

    async def set_remote_answer(self, answer: Dict) -> bool:
        """Set remote answer from client."""
        try:
            self.answer_sdp = answer.get("sdp")
            if not self.answer_sdp:
                logger.error("No SDP in answer")
                return False

            self.is_connected = True
            logger.info(f"✓ WebRTC connection established: {self.session_id}")

            if self.on_connection_state_change:
                await self.on_connection_state_change("connected")

            return True

        except Exception as e:
            logger.error(f"Error setting remote answer: {e}", exc_info=True)
            return False

    async def receive_audio_chunk(self, audio_bytes: bytes):
        """Process incoming audio chunk."""
        try:
            if self.on_audio_chunk and self.is_connected:
                await self.on_audio_chunk(audio_bytes)
        except Exception as e:
            logger.error(f"Error processing audio chunk: {e}", exc_info=True)

    async def close(self):
        """Close WebRTC connection."""
        try:
            self.is_connected = False
            logger.info(f"✓ WebRTC Session closed: {self.session_id}")
        except Exception as e:
            logger.error(f"Error closing WebRTC session: {e}", exc_info=True)


class WebRTCService:
    """Manages WebRTC sessions for real-time interviews."""

    def __init__(self):
        self.sessions: Dict[UUID, WebRTCSession] = {}
        logger.info("✓ WebRTC Service initialized")

    async def create_session(self, session_id: UUID) -> WebRTCSession:
        """Create a new WebRTC session."""
        try:
            if session_id in self.sessions:
                await self.sessions[session_id].close()

            session = WebRTCSession(session_id)
            await session.initialize()
            self.sessions[session_id] = session

            return session

        except Exception as e:
            logger.error(f"Error creating WebRTC session: {e}", exc_info=True)
            raise

    async def get_session(self, session_id: UUID) -> Optional[WebRTCSession]:
        """Get existing WebRTC session."""
        return self.sessions.get(session_id)

    async def close_session(self, session_id: UUID):
        """Close a WebRTC session."""
        if session_id in self.sessions:
            await self.sessions[session_id].close()
            del self.sessions[session_id]
            logger.info(f"✓ WebRTC session closed: {session_id}")

    def get_stats(self) -> Dict:
        """Get statistics about active WebRTC sessions."""
        return {
            "total_sessions": len(self.sessions),
            "active_connections": sum(1 for s in self.sessions.values() if s.is_connected),
            "sessions": {
                str(sid): {
                    "is_connected": session.is_connected,
                    "offer_sdp_length": len(session.offer_sdp or "")
                }
                for sid, session in self.sessions.items()
            }
        }


# Global singleton instance
webrtc_service = WebRTCService()

