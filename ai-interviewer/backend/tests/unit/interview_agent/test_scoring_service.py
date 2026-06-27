import pytest
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4
from datetime import datetime

from app.services.interview_agent.scoring_service import ScoringService
from app.schemas.interview_agent.interview_context import Evaluation
from app.schemas.interview_score import InterviewScoreCreate, ScoreType

@pytest.fixture
def mock_crud_interview_score():
    """Fixture to mock the crud_interview_score."""
    with patch('app.services.interview_agent.scoring_service.crud_interview_score', new_callable=AsyncMock) as mock_crud:
        yield mock_crud

@pytest.fixture
def scoring_service_instance():
    """Fixture to provide an instance of ScoringService."""
    return ScoringService()

@pytest.fixture
def sample_evaluation():
    """Fixture to provide a sample Evaluation."""
    return Evaluation(
        id=uuid4(),
        answer_id=uuid4(),
        score=4.0,
        feedback="Good definition.",
        confidence=0.9,
        strengths=["Clear", "Accurate"],
        weaknesses=[],
        suggested_follow_up_topics=["JVM architecture"]
    )

@pytest.fixture
def sample_interview_id():
    return uuid4()

@pytest.fixture
def sample_question_id():
    return uuid4()

@pytest.mark.asyncio
async def test_record_and_process_score_success(scoring_service_instance, mock_crud_interview_score, sample_interview_id, sample_question_id, sample_evaluation):
    """
    Test successful recording and processing of a question-level score.
    """
    mock_crud_interview_score.create.return_value = AsyncMock() # Mock the DB object returned

    interview_score_create = await scoring_service_instance.record_and_process_score(
        AsyncMock(), # Mock db session
        sample_interview_id,
        sample_question_id,
        sample_evaluation
    )

    mock_crud_interview_score.create.assert_called_once()
    assert isinstance(interview_score_create, InterviewScoreCreate)
    assert interview_score_create.interview_id == sample_interview_id
    assert interview_score_create.interview_question_id == sample_question_id
    assert interview_score_create.score_type == ScoreType.QUESTION_LEVEL
    assert interview_score_create.score_value == sample_evaluation.score
    assert interview_score_create.feedback == sample_evaluation.feedback

@pytest.mark.asyncio
async def test_calculate_overall_interview_score_success(scoring_service_instance, mock_crud_interview_score, sample_interview_id):
    """
    Test successful calculation of overall interview score.
    """
    mock_crud_interview_score.create.return_value = AsyncMock() # Mock the DB object returned

    evaluations = [
        Evaluation(id=uuid4(), answer_id=uuid4(), score=3.0, feedback="ok", confidence=0.8),
        Evaluation(id=uuid4(), answer_id=uuid4(), score=4.0, feedback="good", confidence=0.9),
        Evaluation(id=uuid4(), answer_id=uuid4(), score=5.0, feedback="excellent", confidence=0.95, strengths=["A"], weaknesses=["B"])
    ]

    overall_score_create = await scoring_service_instance.calculate_overall_interview_score(
        AsyncMock(), # Mock db session
        sample_interview_id,
        evaluations
    )

    mock_crud_interview_score.create.assert_called_once()
    assert isinstance(overall_score_create, InterviewScoreCreate)
    assert overall_score_create.interview_id == sample_interview_id
    assert overall_score_create.score_type == ScoreType.OVERALL_INTERVIEW
    assert overall_score_create.score_value == pytest.approx(4.0) # (3+4+5)/3
    assert "average score of 4.00" in overall_score_create.feedback
    assert "Strengths: A" in overall_score_create.feedback
    assert "Weaknesses: B" in overall_score_create.feedback

@pytest.mark.asyncio
async def test_calculate_overall_interview_score_no_evaluations(scoring_service_instance, mock_crud_interview_score, sample_interview_id):
    """
    Test overall score calculation when no evaluations are provided.
    """
    mock_crud_interview_score.create.return_value = AsyncMock()

    overall_score_create = await scoring_service_instance.calculate_overall_interview_score(
        AsyncMock(), # Mock db session
        sample_interview_id,
        []
    )

    mock_crud_interview_score.create.assert_called_once()
    assert isinstance(overall_score_create, InterviewScoreCreate)
    assert overall_score_create.score_value == 0.0
    assert overall_score_create.feedback == "No questions answered."
