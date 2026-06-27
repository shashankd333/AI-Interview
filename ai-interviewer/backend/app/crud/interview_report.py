from app.crud.base import CRUDBase
from app.models.interview_report import InterviewReport
from app.schemas.interview_report import InterviewReportCreate, InterviewReportUpdate # Will be defined later

class CRUDInterviewReport(CRUDBase[InterviewReport, InterviewReportCreate, InterviewReportUpdate]):
    pass # CRUDBase provides sufficient generic methods for now

interview_report = CRUDInterviewReport(InterviewReport)
