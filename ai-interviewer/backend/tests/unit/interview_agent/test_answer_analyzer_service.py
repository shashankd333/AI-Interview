import pytest
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4
from datetime import datetime

from app.services.interview_agent.answer_analyzer_service import AnswerAnalyzerService
from app.schemas.interview_agent.interview_context import InterviewContext, Question, Answer, Evaluation
from app.schemas.interview_agent.prompt import Prompt

@pytest.fixture
def mock_llm_service():
    """Fixture to mock the LLMService."""
    with patch('app.services.interview_agent.answer_analyzer_service.llm_service', new_callable=AsyncMock) as mock_llm:
        yield mock_llm

@pytest.fixture
def answer_analyzer_service_instance():
    """Fixture to provide an instance of AnswerAnalyzerService."""
    return AnswerAnalyzerService()

@pytest.fixture
def sample_interview_context():
    """Fixture to provide a sample InterviewContext."""
    return InterviewContext(
        session_id=uuid4(),
        interview_db_id=uuid4(),
        candidate_db_id=uuid4(),
        user_db_id=uuid4(),
        interview_topic="Java",
        interview_type="technical",
        target_difficulty=3
    )

@pytest.fixture
def sample_question(mock_audio_base64):
    """Fixture to provide a sample Question."""
    return Question(
        id=uuid4(),
        text="What is a JVM?",
        type="technical",
        difficulty=3,
        topic="Java",
        sub_topic="JVM",
        expected_answer="Java Virtual Machine",
        question_audio_base64=mock_audio_base64
    )

@pytest.fixture
def sample_answer():
    """Fixture to provide a sample Answer."""
    return Answer(
        id=uuid4(),
        question_id=uuid4(),
        transcript="A JVM is the virtual machine that enables a computer to run Java programs.",
        received_at=datetime.utcnow()
    )

@pytest.mark.asyncio
async def test_analyze_answer_success(answer_analyzer_service_instance, mock_llm_service, sample_interview_context, sample_question, sample_answer):
    """
    Test successful analysis of an answer.
    """
    mock_llm_service.get_chat_completion.return_value = {
        "score": 4.5,
        "feedback": "Excellent explanation of JVM.",
        "confidence": 0.95,
        "strengths": ["Clear", "Accurate"],
        "weaknesses": [],
        "suggested_follow_up_topics": ["JVM architecture", "Garbage Collection"]
    }

    evaluation = await answer_analyzer_service_instance.analyze_answer(sample_interview_context, sample_question, sample_answer)

    mock_llm_service.get_chat_completion.assert_called_once()
    assert isinstance(evaluation, Evaluation)
    assert evaluation.score == 4.5
    assert evaluation.feedback == "Excellent explanation of JVM."
    assert evaluation.confidence == 0.95
    assert "Clear" in evaluation.strengths
    assert evaluation.answer_id == sample_answer.id

@pytest.mark.asyncio
async def test_analyze_answer_llm_failure(answer_analyzer_service_instance, mock_llm_service, sample_interview_context, sample_question, sample_answer):
    """
    Test answer analysis when LLM call fails.
    """
    mock_llm_service.get_chat_completion.side_effect = Exception("LLM API error")

    evaluation = await answer_analyzer_service_instance.analyze_answer(sample_interview_context, sample_question, sample_answer)

    mock_llm_service.get_chat_completion.assert_called_once()
    assert isinstance(evaluation, Evaluation)
    assert evaluation.score == 0.0
    assert "Could not analyze answer" in evaluation.feedback
    assert "Analysis failed" in evaluation.weaknesses
    assert evaluation.answer_id == sample_answer.id

@pytest.mark.asyncio
async def test_parse_llm_evaluation_response_invalid_json(answer_analyzer_service_instance):
    """
    Test parsing LLM response with invalid JSON.
    """
    with pytest.raises(ValueError, match="LLM response is not valid JSON for evaluation."):
        answer_analyzer_service_instance._parse_llm_evaluation_response("invalid json")

@pytest.mark.asyncio
async def test_parse_llm_evaluation_response_missing_score(answer_analyzer_service_instance):
    """
    Test parsing LLM response missing 'score'.
    """
    with pytest.raises(ValueError, match="LLM response missing valid 'score'."):
        answer_analyzer_service_instance._parse_llm_evaluation_response({"feedback": "ok"})

@pytest.mark.asyncio
async def test_parse_llm_evaluation_response_missing_feedback(answer_analyzer_service_instance):
    """
    Test parsing LLM response missing 'feedback'.
    """
    with pytest.raises(ValueError, match="LLM response missing valid 'feedback'."):
        answer_analyzer_service_instance._parse_llm_evaluation_response({"score": 3.0})
