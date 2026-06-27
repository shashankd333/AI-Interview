from app.crud.base import CRUDBase
from app.models.interview import Interview
from app.schemas.interview import InterviewCreate, InterviewUpdate # Will be defined later

class CRUDInterview(CRUDBase[Interview, InterviewCreate, InterviewUpdate]):
    pass # CRUDBase provides sufficient generic methods for now

interview = CRUDInterview(Interview)
