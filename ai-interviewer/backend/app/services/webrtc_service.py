"""
WebRTC Service for Ultra-Low Latency Real-time Audio Streaming
Handles bidirectional audio for interview sessions
"""
import asyncio
import logging
from typing import Dict, Optional, Callable
from uuid import UUID

try:
    from aiortc import RTCPeerConnection, RTCSessionDescription
    WEBRTC_AVAILABLE = True
except ImportError:
    RTCPeerConnection = None
    RTCSessionDescription = None
    WEBRTC_AVAILABLE = False

try:
    import av
    AV_AVAILABLE = True
except ImportError:
    av = None
    AV_AVAILABLE = False

from app.core.config import settings

logger = logging.getLogger(__name__)


class WebRTCSession:
    """Manages a single WebRTC session for an interview."""

    def __init__(self, session_id: UUID):
        self.session_id = session_id
        self.pc: Optional[RTCPeerConnection] = None
        self.audio_track = None
        self.local_description = None
        self.remote_description = None
        self.is_connected = False

        # Callbacks for audio events
        self.on_audio_chunk: Optional[Callable] = None
        self.on_connection_state_change: Optional[Callable] = None

        logger.info(f"WebRTC Session created: {session_id}")

    async def initialize(self):
        """Initialize WebRTC peer connection."""
        try:
            self.pc = RTCPeerConnection()

            # Add audio track
            audio_track = self.pc.addTrack(
                av.AudioFrame.get_default_audio_frame_class()(
                    format="s16",
                    layout="mono",
                    samples=settings.AUDIO_CHUNK_SIZE,
                )
            )
            self.audio_track = audio_track

            # Monitor connection state
            @self.pc.on("connectionstatechange")
            async def on_connectionstatechange():
                logger.info(f"Connection state: {self.pc.connectionState}")
                self.is_connected = self.pc.connectionState == "connected"
                if self.on_connection_state_change:
                    await self.on_connection_state_change(self.pc.connectionState)

            # Handle incoming tracks (receive audio from client)
            @self.pc.on("track")
            async def on_track(track):
                logger.info(f"Receiving {track.kind} track from {track.remote_msid}")

                if track.kind == "audio":
                    asyncio.create_task(self._handle_audio_track(track))

            logger.info(f"WebRTC Session initialized: {self.session_id}")

        except Exception as e:
            logger.error(f"Error initializing WebRTC: {e}", exc_info=True)
            raise

    async def _handle_audio_track(self, track):
        """Handle incoming audio from client."""
        try:
            while True:
                frame = await track.recv()

                if isinstance(frame, av.AudioFrame):
                    # Convert to raw PCM 16-bit mono
                    audio_data = frame.to_ndarray()

                    # Convert to bytes
                    audio_bytes = audio_data.astype(np.int16).tobytes()

                    # Call the audio chunk handler
                    if self.on_audio_chunk:
                        await self.on_audio_chunk(audio_bytes)

        except asyncio.CancelledError:
            logger.info(f"Audio track handling cancelled for {self.session_id}")
        except Exception as e:
            logger.error(f"Error handling audio track: {e}", exc_info=True)

    async def create_offer(self) -> Dict:
        """Create WebRTC offer."""
        try:
            offer = await self.pc.createOffer()
            await self.pc.setLocalDescription(offer)
            self.local_description = self.pc.localDescription

            return {
                "type": self.pc.localDescription.type,
                "sdp": self.pc.localDescription.sdp
            }
        except Exception as e:
            logger.error(f"Error creating offer: {e}", exc_info=True)
            raise

    async def set_remote_answer(self, answer: Dict) -> bool:
        """Set remote answer from client."""
        try:
            sdp = answer.get("sdp")
            if not sdp:
                logger.error("No SDP in answer")
                return False

            await self.pc.setRemoteDescription(
                RTCSessionDescription(sdp=sdp, type="answer")
            )
            self.remote_description = self.pc.remoteDescription
            logger.info(f"Remote description set for {self.session_id}")
            return True

        except Exception as e:
            logger.error(f"Error setting remote answer: {e}", exc_info=True)
            return False

    async def send_audio(self, audio_bytes: bytes):
        """Send audio to client via WebRTC."""
        try:
            if not self.audio_track or not self.is_connected:
                logger.warning("WebRTC not connected, cannot send audio")
                return

            # Convert bytes to audio frame
            audio_array = np.frombuffer(audio_bytes, dtype=np.int16)

            # Create and send frame
            frame = av.AudioFrame.from_ndarray(
                audio_array.reshape(1, -1),  # Reshape to (channels, samples)
                format="s16",
                layout="mono"
            )

            self.audio_track.send(frame)

        except Exception as e:
            logger.error(f"Error sending audio: {e}", exc_info=True)

    async def close(self):
        """Close WebRTC connection."""
        try:
            if self.pc:
                await self.pc.close()
            logger.info(f"WebRTC Session closed: {self.session_id}")
        except Exception as e:
            logger.error(f"Error closing WebRTC session: {e}", exc_info=True)


class WebRTCService:
    """
    Manages WebRTC connections for real-time interview sessions.
    Provides low-latency bidirectional audio streaming.
    """

    def __init__(self):
        self.sessions: Dict[UUID, WebRTCSession] = {}
        logger.info("WebRTC Service initialized")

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
            logger.info(f"WebRTC session closed: {session_id}")

    def get_stats(self) -> Dict:
        """Get statistics about active WebRTC sessions."""
        return {
            "total_sessions": len(self.sessions),
            "active_connections": sum(1 for s in self.sessions.values() if s.is_connected),
            "sessions": {
                str(sid): {
                    "is_connected": session.is_connected,
                    "has_pc": session.pc is not None
                }
                for sid, session in self.sessions.items()
            }
        }


# Global singleton instance
webrtc_service = WebRTCService()

