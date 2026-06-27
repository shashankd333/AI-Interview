import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from uuid import UUID, uuid4
from datetime import datetime

from app.services.interview_agent.report_generator_service import ReportGeneratorService
from app.schemas.interview_agent.interview_context import InterviewContext, Question, Answer, Evaluation, CandidateProfile
from app.schemas.interview_agent.interview_recommendation import InterviewRecommendation
from app.schemas.interview_report import InterviewReportCreate

@pytest.fixture
def mock_llm_service():
    """Fixture to mock the LLMService."""
    with patch('app.services.interview_agent.report_generator_service.llm_service', new_callable=AsyncMock) as mock_llm:
        yield mock_llm

@pytest.fixture
def mock_crud_report_service():
    """Fixture to mock the crud_report_service."""
    with patch('app.services.interview_agent.report_generator_service.crud_report_service', new_callable=AsyncMock) as mock_crud:
        yield mock_crud

@pytest.fixture
def report_generator_service_instance(mock_crud_report_service):
    """Fixture to provide an instance of ReportGeneratorService."""
    return ReportGeneratorService()

@pytest.fixture
def sample_interview_context_for_report(mock_audio_base64):
    """Fixture to provide a sample InterviewContext with data for report generation."""
    session_id = uuid4()
    interview_db_id = uuid4()
    candidate_db_id = uuid4()
    user_db_id = uuid4()

    context = InterviewContext(
        session_id=session_id,
        interview_db_id=interview_db_id,
        candidate_db_id=candidate_db_id,
        user_db_id=user_db_id,
        interview_topic="Java",
        interview_type="technical",
        target_difficulty=3,
        candidate_profile=CandidateProfile(
            strengths=["OOP basics"],
            weaknesses=["Concurrency"],
            topics_covered={"Java": 2},
            topics_mastered={"Java": 3.5}
        )
    )

    q1_id = uuid4()
    q1 = Question(id=q1_id, text="Q1: Explain DI.", type="technical", difficulty=3, topic="Java", question_audio_base64=mock_audio_base64)
    a1 = Answer(id=uuid4(), question_id=q1_id, transcript="DI is a design pattern.", received_at=datetime.utcnow())
    e1 = Evaluation(id=uuid4(), answer_id=a1.id, score=4.0, feedback="Good.", confidence=0.9, strengths=["Clear"], weaknesses=[])

    q2_id = uuid4()
    q2 = Question(id=q2_id, text="Q2: Race condition?", type="technical", difficulty=4, topic="Java", sub_topic="Concurrency", question_audio_base64=mock_audio_base64)
    a2 = Answer(id=uuid4(), question_id=q2_id, transcript="It's when threads access shared data.", received_at=datetime.utcnow())
    e2 = Evaluation(id=uuid4(), answer_id=a2.id, score=2.0, feedback="Needs more detail.", confidence=0.6, strengths=[], weaknesses=["Lacks depth"])

    context.questions_asked.extend([q1, q2])
    context.answers_received.extend([a1, a2])
    context.evaluations.extend([e1, e2])
    context.conversation_history.extend([
        {"role": "assistant", "content": q1.text},
        {"role": "user", "content": a1.transcript},
        {"role": "assistant", "content": e1.feedback},
        {"role": "assistant", "content": q2.text},
        {"role": "user", "content": a2.transcript},
        {"role": "assistant", "content": e2.feedback},
    ])
    context.interview_completed = True
    context.end_time = datetime.utcnow()

    return context

@pytest.fixture
def mock_db_session():
    return AsyncMock(spec=AsyncSession)

@pytest.mark.asyncio
async def test_generate_final_report_success(report_generator_service_instance, mock_llm_service, mock_crud_report_service, sample_interview_context_for_report, mock_db_session):
    """
    Test successful generation of a final report.
    """
    mock_llm_service.get_chat_completion.return_value = {
        "overall_score": 3.5,
        "summary": "Candidate showed foundational knowledge.",
        "strengths": ["Clear communication"],
        "weaknesses": ["Weak in concurrency"],
        "areas_for_improvement": ["Thread synchronization"],
        "hiring_recommendation": "Hire with reservations",
        "detailed_feedback": {"technical_score": 3.5, "communication_score": 4.0}
    }
    mock_crud_report_service.create_interview_report.return_value = MagicMock()

    recommendation = await report_generator_service_instance.generate_final_report(mock_db_session, sample_interview_context_for_report)

    mock_llm_service.get_chat_completion.assert_called_once()
    mock_crud_report_service.create_interview_report.assert_called_once()

    assert isinstance(recommendation, InterviewRecommendation)
    assert recommendation.overall_score == 3.5
    assert recommendation.summary == "Candidate showed foundational knowledge."
    assert "Clear communication" in recommendation.strengths
    assert "Weak in concurrency" in recommendation.weaknesses
    assert recommendation.hiring_recommendation == "Hire with reservations"
    assert recommendation.interview_id == sample_interview_context_for_report.interview_db_id

@pytest.mark.asyncio
async def test_generate_final_report_llm_failure(report_generator_service_instance, mock_llm_service, mock_crud_report_service, sample_interview_context_for_report, mock_db_session):
    """
    Test report generation when LLM call fails.
    """
    mock_llm_service.get_chat_completion.side_effect = Exception("LLM API error")
    mock_crud_report_service.create_interview_report.return_value = MagicMock()

    recommendation = await report_generator_service_instance.generate_final_report(mock_db_session, sample_interview_context_for_report)

    mock_llm_service.get_chat_completion.assert_called_once()
    # Report should still be persisted with error details
    mock_crud_report_service.create_interview_report.assert_called_once()

    assert isinstance(recommendation, InterviewRecommendation)
    assert recommendation.overall_score == 0.0
    assert "Report generation failed" in recommendation.summary
    assert recommendation.hiring_recommendation == "Error"
    assert "error" in recommendation.raw_ai_report

@pytest.mark.asyncio
async def test_parse_llm_report_response_invalid_json(report_generator_service_instance):
    """
    Test parsing LLM response with invalid JSON.
    """
    with pytest.raises(ValueError, match="LLM response is not valid JSON for report."):
        report_generator_service_instance._parse_llm_report_response("invalid json")

@pytest.mark.asyncio
async def test_parse_llm_report_response_missing_score(report_generator_service_instance):
    """
    Test parsing LLM response missing 'overall_score'.
    """
    with pytest.raises(ValueError, match="LLM response missing valid 'overall_score'."):
        report_generator_service_instance._parse_llm_report_response({"summary": "ok"})

@pytest.mark.asyncio
async def test_parse_llm_report_response_missing_summary(report_generator_service_instance):
    """
    Test parsing LLM response missing 'summary'.
    """
    with pytest.raises(ValueError, match="LLM response missing valid 'summary'."):
        report_generator_service_instance._parse_llm_report_response({"overall_score": 3.0})
