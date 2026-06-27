from fastapi import APIRouter

from app.api.v1.endpoints import auth, users, candidates, interviews, transcripts, websockets, candidate_portal, database
from app.api.v1 import realtime_interview

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(candidates.router, prefix="/candidates", tags=["candidates"])
api_router.include_router(candidate_portal.router, prefix="/candidate-portal", tags=["candidate-portal"])
api_router.include_router(interviews.router, prefix="/interviews", tags=["interviews"])
api_router.include_router(transcripts.router, prefix="/transcripts", tags=["transcripts"])
api_router.include_router(websockets.router, prefix="/ws", tags=["websockets"])
api_router.include_router(realtime_interview.router)  # Real-time WebRTC interview endpoints
api_router.include_router(database.router, prefix="/database", tags=["database"])
