import pytest
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

from app.services.interview_agent.question_generator_service import QuestionGeneratorService
from app.schemas.interview_agent.interview_context import InterviewContext, Question, Answer, Evaluation
from app.schemas.interview_agent.prompt import Prompt

@pytest.fixture
def mock_llm_service():
    """Fixture to mock the LLMService."""
    with patch('app.services.interview_agent.question_generator_service.llm_service', new_callable=AsyncMock) as mock_llm:
        yield mock_llm

@pytest.fixture
def question_generator_service_instance():
    """Fixture to provide an instance of QuestionGeneratorService."""
    return QuestionGeneratorService()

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
        received_at=pytest.approx(0) # Mock datetime
    )

@pytest.fixture
def sample_evaluation():
    """Fixture to provide a sample Evaluation."""
    return Evaluation(
        id=uuid4(),
        answer_id=uuid4(),
        score=4.0,
        feedback="Good definition.",
        confidence=0.9,
        strengths=["Definition"],
        weaknesses=[],
        suggested_follow_up_topics=["JVM architecture"]
    )

@pytest.mark.asyncio
async def test_generate_initial_question_success(question_generator_service_instance, mock_llm_service, sample_interview_context):
    """
    Test successful generation of an initial question.
    """
    mock_llm_service.get_chat_completion.return_value = {
        "question_text": "Explain garbage collection in Java.",
        "difficulty": 4,
        "topic": "Java",
        "sub_topic": "Memory Management",
        "expected_answer": "Automatic memory management"
    }

    question = await question_generator_service_instance.generate_initial_question(sample_interview_context)

    mock_llm_service.get_chat_completion.assert_called_once()
    assert isinstance(question, Question)
    assert question.text == "Explain garbage collection in Java."
    assert question.difficulty == 4
    assert question.topic == "Java"
    assert question.sub_topic == "Memory Management"

@pytest.mark.asyncio
async def test_generate_initial_question_llm_failure(question_generator_service_instance, mock_llm_service, sample_interview_context):
    """
    Test initial question generation when LLM call fails.
    """
    mock_llm_service.get_chat_completion.side_effect = Exception("LLM API error")

    question = await question_generator_service_instance.generate_initial_question(sample_interview_context)

    mock_llm_service.get_chat_completion.assert_called_once()
    assert isinstance(question, Question)
    assert "Could you tell me about your experience with Java?" in question.text # Fallback question
    assert question.difficulty == sample_interview_context.target_difficulty
    assert "error" in question.metadata

@pytest.mark.asyncio
async def test_generate_follow_up_question_success(question_generator_service_instance, mock_llm_service, sample_interview_context, sample_question, sample_answer, sample_evaluation):
    """
    Test successful generation of a follow-up question.
    """
    mock_llm_service.get_chat_completion.return_value = {
        "question_text": "How does the JVM handle memory allocation for objects?",
        "difficulty_adjustment": 1,
        "topic": "Java",
        "sub_topic": "Memory Management",
        "expected_answer": "Heap and Stack"
    }

    follow_up_question = await question_generator_service_instance.generate_follow_up_question(
        sample_interview_context, sample_question, sample_answer.transcript, sample_evaluation.feedback
    )

    mock_llm_service.get_chat_completion.assert_called_once()
    assert isinstance(follow_up_question, Question)
    assert follow_up_question.text == "How does the JVM handle memory allocation for objects?"
    assert follow_up_question.difficulty == sample_question.difficulty + 1 # Difficulty adjusted
    assert follow_up_question.topic == "Java"
    assert follow_up_question.sub_topic == "Memory Management"

@pytest.mark.asyncio
async def test_generate_follow_up_question_llm_failure(question_generator_service_instance, mock_llm_service, sample_interview_context, sample_question, sample_answer, sample_evaluation):
    """
    Test follow-up question generation when LLM call fails.
    """
    mock_llm_service.get_chat_completion.side_effect = Exception("LLM API error")

    follow_up_question = await question_generator_service_instance.generate_follow_up_question(
        sample_interview_context, sample_question, sample_answer.transcript, sample_evaluation.feedback
    )

    mock_llm_service.get_chat_completion.assert_called_once()
    assert isinstance(follow_up_question, Question)
    assert "Can you elaborate further on your previous point?" in follow_up_question.text # Fallback
    assert follow_up_question.difficulty == sample_question.difficulty
    assert "error" in follow_up_question.metadata

@pytest.mark.asyncio
async def test_parse_llm_question_response_invalid_json(question_generator_service_instance):
    """
    Test parsing LLM response with invalid JSON.
    """
    with pytest.raises(ValueError, match="LLM response is not valid JSON."):
        question_generator_service_instance._parse_llm_question_response("invalid json")

@pytest.mark.asyncio
async def test_parse_llm_question_response_missing_text(question_generator_service_instance):
    """
    Test parsing LLM response missing 'question_text'.
    """
    with pytest.raises(ValueError, match="LLM response missing 'question_text'."):
        question_generator_service_instance._parse_llm_question_response({"difficulty": 3})
