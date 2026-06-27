from app.crud.base import CRUDBase
from app.models.interview_question import InterviewQuestion
from app.schemas.interview_question import InterviewQuestionCreate, InterviewQuestionUpdate # Will be defined later

class CRUDInterviewQuestion(CRUDBase[InterviewQuestion, InterviewQuestionCreate, InterviewQuestionUpdate]):
    pass # CRUDBase provides sufficient generic methods for now

interview_question = CRUDInterviewQuestion(InterviewQuestion)
