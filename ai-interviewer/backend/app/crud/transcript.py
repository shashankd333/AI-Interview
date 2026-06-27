from app.crud.base import CRUDBase
from app.models.transcript import Transcript
from app.schemas.transcript import TranscriptCreate, TranscriptUpdate # Will be defined later

class CRUDTranscript(CRUDBase[Transcript, TranscriptCreate, TranscriptUpdate]):
    pass # CRUDBase provides sufficient generic methods for now

transcript = CRUDTranscript(Transcript)
