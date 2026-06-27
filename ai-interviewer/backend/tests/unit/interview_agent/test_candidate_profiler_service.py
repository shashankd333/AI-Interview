import pytest
from uuid import uuid4
from datetime import datetime

from app.services.interview_agent.candidate_profiler_service import CandidateProfilerService
from app.schemas.interview_agent.interview_context import InterviewContext, Question, Answer, Evaluation, CandidateProfile

@pytest.fixture
def candidate_profiler_service_instance():
    """Fixture to provide an instance of CandidateProfilerService."""
    return CandidateProfilerService()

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
        target_difficulty=3,
        candidate_profile=CandidateProfile(
            strengths=["OOP basics"],
            weaknesses=["Concurrency"],
            topics_covered={"Java": 1},
            topics_mastered={"Java": 3.0}
        )
    )

@pytest.fixture
def sample_question_1(mock_audio_base64):
    """Fixture to provide a sample Question."""
    return Question(
        id=uuid4(),
        text="Explain Dependency Injection.",
        type="technical",
        difficulty=3,
        topic="Java",
        sub_topic="Spring",
        expected_answer="IOC principle",
        question_audio_base64=mock_audio_base64
    )

@pytest.fixture
def sample_evaluation_1():
    """Fixture to provide a sample Evaluation."""
    return Evaluation(
        id=uuid4(),
        answer_id=uuid4(),
        score=4.0,
        feedback="Good explanation of DI.",
        confidence=0.9,
        strengths=["Clear explanation"],
        weaknesses=[],
        suggested_follow_up_topics=["DI types"]
    )

@pytest.fixture
def sample_question_2(mock_audio_base64):
    """Fixture to provide another sample Question."""
    return Question(
        id=uuid4(),
        text="What is a race condition?",
        type="technical",
        difficulty=4,
        topic="Java",
        sub_topic="Concurrency",
        expected_answer="Multiple threads accessing shared resource",
        question_audio_base64=mock_audio_base64
    )

@pytest.fixture
def sample_evaluation_2():
    """Fixture to provide another sample Evaluation."""
    return Evaluation(
        id=uuid4(),
        answer_id=uuid4(),
        score=2.0,
        feedback="Struggled with the concept.",
        confidence=0.6,
        strengths=[],
        weaknesses=["Lack of understanding"],
        suggested_follow_up_topics=["Thread safety"]
    )

@pytest.mark.asyncio
async def test_update_candidate_profile_initial(candidate_profiler_service_instance, sample_interview_context, sample_question_1, sample_evaluation_1):
    """
    Test updating candidate profile with a new question and evaluation.
    """
    # Simulate adding evaluation to context for overall score calculation
    sample_interview_context.evaluations.append(sample_evaluation_1)

    candidate_profiler_service_instance.update_candidate_profile(sample_interview_context, sample_question_1, sample_evaluation_1)

    profile = sample_interview_context.candidate_profile
    assert "Clear explanation" in profile.strengths
    assert "Concurrency" in profile.weaknesses # Existing weakness
    assert profile.topics_covered["Java"] == 2 # Initial 1 + new 1
    assert profile.topics_covered["Java.Spring"] == 1
    assert profile.topics_mastered["Java"] == pytest.approx(3.5) # (3.0 + 4.0) / 2
    assert profile.topics_mastered["Java.Spring"] == pytest.approx(4.0)
    assert profile.overall_score_estimate == pytest.approx(4.0)

@pytest.mark.asyncio
async def test_update_candidate_profile_multiple_updates(candidate_profiler_service_instance, sample_interview_context, sample_question_1, sample_evaluation_1, sample_question_2, sample_evaluation_2):
    """
    Test updating candidate profile with multiple questions and evaluations.
    """
    # Simulate adding evaluations to context for overall score calculation
    sample_interview_context.evaluations.append(sample_evaluation_1)
    sample_interview_context.evaluations.append(sample_evaluation_2)

    # First update
    candidate_profiler_service_instance.update_candidate_profile(sample_interview_context, sample_question_1, sample_evaluation_1)
    # Second update
    candidate_profiler_service_instance.update_candidate_profile(sample_interview_context, sample_question_2, sample_evaluation_2)

    profile = sample_interview_context.candidate_profile
    assert "Clear explanation" in profile.strengths
    assert "Concurrency" in profile.weaknesses
    assert "Lack of understanding" in profile.weaknesses

    assert profile.topics_covered["Java"] == 3 # Initial 1 + Q1 + Q2
    assert profile.topics_covered["Java.Spring"] == 1
    assert profile.topics_covered["Java.Concurrency"] == 1

    # ( (3.0+4.0)/2 + 2.0 ) / 2 = (3.5 + 2.0) / 2 = 2.75
    assert profile.topics_mastered["Java"] == pytest.approx(2.75) 
    assert profile.topics_mastered["Java.Spring"] == pytest.approx(4.0)
    assert profile.topics_mastered["Java.Concurrency"] == pytest.approx(2.0)

    # (4.0 + 2.0) / 2 = 3.0 (average of evaluations in context)
    assert profile.overall_score_estimate == pytest.approx(3.0)
