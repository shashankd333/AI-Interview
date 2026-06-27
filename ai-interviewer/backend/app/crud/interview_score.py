from app.crud.base import CRUDBase
from app.models.interview_score import InterviewScore
from app.schemas.interview_score import InterviewScoreCreate, InterviewScoreUpdate # Will be defined later

class CRUDInterviewScore(CRUDBase[InterviewScore, InterviewScoreCreate, InterviewScoreUpdate]):
    pass # CRUDBase provides sufficient generic methods for now

interview_score = CRUDInterviewScore(InterviewScore)
