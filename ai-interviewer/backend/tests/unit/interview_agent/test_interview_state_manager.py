import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from uuid import UUID, uuid4
from datetime import datetime

from app.services.interview_agent.interview_state_manager import InterviewStateManager
from app.schemas.interview_agent.interview_context import InterviewContext, Question, Answer, Evaluation, CandidateProfile
from app.schemas.interview_score import InterviewScoreCreate, ScoreType
from app.schemas.transcript import TranscriptCreate
from app.models.interview import InterviewStatus

@pytest.fixture
def mock_question_generator_service():
    with patch('app.services.interview_agent.interview_state_manager.question_generator_service', new_callable=AsyncMock) as mock:
        yield mock

@pytest.fixture
def mock_answer_analyzer_service():
    with patch('app.services.interview_agent.interview_state_manager.answer_analyzer_service', new_callable=AsyncMock) as mock:
        yield mock

@pytest.fixture
def mock_scoring_service():
    with patch('app.services.interview_agent.interview_state_manager.scoring_service', new_callable=AsyncMock) as mock:
        yield mock

@pytest.fixture
def mock_follow_up_question_service():
    with patch('app.services.interview_agent.interview_state_manager.follow_up_question_service', new_callable=AsyncMock) as mock:
        yield mock

@pytest.fixture
def mock_candidate_profiler_service():
    with patch('app.services.interview_agent.interview_state_manager.candidate_profiler_service', new_callable=MagicMock) as mock: # MagicMock for sync methods
        yield mock

@pytest.fixture
def mock_report_generator_service():
    with patch('app.services.interview_agent.interview_state_manager.report_generator_service', new_callable=AsyncMock) as mock:
        yield mock

@pytest.fixture
def mock_tts_service():
    with patch('app.services.interview_agent.interview_state_manager.TextToSpeechService', new_callable=MagicMock) as mock:
        mock_instance = mock.return_value
        mock_instance.generate_speech_audio.return_value = "static/audio/test.wav"
        yield mock_instance

@pytest.fixture
def mock_crud_transcript():
    with patch('app.services.interview_agent.interview_state_manager.crud_transcript', new_callable=AsyncMock) as mock:
        yield mock

@pytest.fixture
def mock_crud_interview_question():
    with patch('app.services.interview_agent.interview_state_manager.crud_interview_question', new_callable=AsyncMock) as mock:
        yield mock

@pytest.fixture
def mock_crud_interview():
    with patch('app.services.interview_agent.interview_state_manager.crud_interview', new_callable=AsyncMock) as mock:
        yield mock

@pytest.fixture
def interview_state_manager_instance(mock_tts_service): # Inject mock_tts_service
    """Fixture to provide an instance of InterviewStateManager."""
    return InterviewStateManager()

@pytest.fixture
def sample_interview_id():
    return uuid4()

@pytest.fixture
def sample_candidate_id():
    return uuid4()

@pytest.fixture
def sample_user_id():
    return uuid4()

@pytest.fixture
def mock_db_session():
    return AsyncMock(spec=AsyncSession)

@pytest.mark.asyncio
async def test_create_interview_context(interview_state_manager_instance, sample_interview_id, sample_candidate_id, sample_user_id):
    context = interview_state_manager_instance.create_interview_context(
        session_id=sample_interview_id,
        interview_db_id=sample_interview_id,
        candidate_db_id=sample_candidate_id,
        user_db_id=sample_user_id,
        interview_topic="Java",
        interview_type="technical",
        target_difficulty=3
    )
    assert context.session_id == sample_interview_id
    assert interview_state_manager_instance.get_interview_context(sample_interview_id) == context

@pytest.mark.asyncio
async def test_get_next_question_initial(
    interview_state_manager_instance,
    mock_question_generator_service,
    mock_crud_interview_question,
    mock_crud_transcript,
    mock_crud_interview,
    mock_db_session,
    sample_interview_id,
    sample_candidate_id,
    sample_user_id,
    mock_audio_base64
):
    context = interview_state_manager_instance.create_interview_context(
        session_id=sample_interview_id,
        interview_db_id=sample_interview_id,
        candidate_db_id=sample_candidate_id,
        user_db_id=sample_user_id,
        interview_topic="Java",
        interview_type="technical",
        target_difficulty=3
    )
    
    mock_question_generator_service.generate_initial_question.return_value = Question(
        id=uuid4(), text="Initial Q", type="technical", difficulty=3, topic="Java", question_audio_base64=mock_audio_base64
    )
    mock_crud_interview_question.create.return_value = MagicMock(id=uuid4()) # Mock DB question ID
    mock_crud_interview.get.return_value = MagicMock(status=InterviewStatus.SCHEDULED)

    result = await interview_state_manager_instance.get_next_question(mock_db_session, sample_interview_id)

    mock_question_generator_service.generate_initial_question.assert_called_once_with(context)
    mock_crud_interview_question.create.assert_called_once()
    mock_crud_transcript.create.assert_called_once()
    mock_crud_interview.update.assert_called_once() # Status updated to IN_PROGRESS
    assert result["question_text"] == "Initial Q"
    assert result["question_audio_url"] is not None
    assert not result["interview_completed"]
    assert len(context.questions_asked) == 1
    assert context.current_question_index == 1

@pytest.mark.asyncio
async def test_process_candidate_answer_and_get_next_question(
    interview_state_manager_instance,
    mock_question_generator_service,
    mock_answer_analyzer_service,
    mock_scoring_service,
    mock_follow_up_question_service,
    mock_candidate_profiler_service,
    mock_crud_transcript,
    mock_crud_interview_question,
    mock_db_session,
    sample_interview_id,
    sample_candidate_id,
    sample_user_id,
    mock_audio_base64
):
    context = interview_state_manager_instance.create_interview_context(
        session_id=sample_interview_id,
        interview_db_id=sample_interview_id,
        candidate_db_id=sample_candidate_id,
        user_db_id=sample_user_id,
        interview_topic="Java",
        interview_type="technical",
        target_difficulty=3
    )

    # Simulate initial question being asked
    initial_question_id = uuid4()
    context.questions_asked.append(Question(id=initial_question_id, text="Initial Q", type="technical", difficulty=3, topic="Java", question_audio_base64=mock_audio_base64))
    context.current_question_index = 1

    candidate_transcript = "My answer to initial question."
    
    mock_answer_analyzer_service.analyze_answer.return_value = Evaluation(
        id=uuid4(), answer_id=uuid4(), score=3.5, feedback="Good.", confidence=0.8
    )
    mock_scoring_service.record_and_process_score.return_value = AsyncMock()
    mock_follow_up_question_service.generate_follow_up_question.return_value = Question(
        id=uuid4(), text="Follow-up Q", type="technical", difficulty=4, topic="Java", question_audio_base64=mock_audio_base64
    )
    mock_crud_interview_question.create.return_value = MagicMock(id=uuid4()) # Mock DB question ID

    result = await interview_state_manager_instance.process_candidate_answer(mock_db_session, sample_interview_id, candidate_transcript)
    
    # After processing answer, it should immediately get the next question
    next_question_result = await interview_state_manager_instance.get_next_question(mock_db_session, sample_interview_id)


    mock_crud_transcript.create.assert_called() # Called for candidate answer
    mock_answer_analyzer_service.analyze_answer.assert_called_once()
    mock_scoring_service.record_and_process_score.assert_called_once()
    mock_candidate_profiler_service.update_candidate_profile.assert_called_once()
    mock_follow_up_question_service.generate_follow_up_question.assert_called_once()
    mock_crud_interview_question.create.assert_called() # Called for follow-up question
    
    assert result["transcript"] == candidate_transcript
    assert result["evaluation"]["score"] == 3.5
    assert not result["interview_completed"]
    assert next_question_result["question_text"] == "Follow-up Q"
    assert next_question_result["question_audio_url"] is not None
    assert len(context.answers_received) == 1
    assert len(context.evaluations) == 1
    assert len(context.questions_asked) == 2 # Initial + Follow-up
    assert context.current_question_index == 2

@pytest.mark.asyncio
async def test_interview_completion(
    interview_state_manager_instance,
    mock_question_generator_service,
    mock_answer_analyzer_service,
    mock_scoring_service,
    mock_follow_up_question_service,
    mock_candidate_profiler_service,
    mock_report_generator_service, # Used for final report
    mock_crud_transcript,
    mock_crud_interview_question,
    mock_crud_interview,
    mock_db_session,
    sample_interview_id,
    sample_candidate_id,
    sample_user_id,
    mock_audio_base64
):
    context = interview_state_manager_instance.create_interview_context(
        session_id=sample_interview_id,
        interview_db_id=sample_interview_id,
        candidate_db_id=sample_candidate_id,
        user_db_id=sample_user_id,
        interview_topic="Java",
        interview_type="technical",
        target_difficulty=3
    )

    # Simulate 4 questions asked and answered
    for i in range(4):
        q_id = uuid4()
        context.questions_asked.append(Question(id=q_id, text=f"Q{i+1}", type="technical", difficulty=3, topic="Java", question_audio_base64=mock_audio_base64))
        context.answers_received.append(Answer(id=uuid4(), question_id=q_id, transcript=f"Answer {i+1}", received_at=datetime.utcnow()))
        context.evaluations.append(Evaluation(id=uuid4(), answer_id=uuid4(), score=3.0, feedback="ok", confidence=0.8))
    context.current_question_index = 4

    # Simulate the 5th question and answer, which should trigger completion
    final_question_id = uuid4()
    context.questions_asked.append(Question(id=final_question_id, text="Final Q", type="technical", difficulty=3, topic="Java", question_audio_base64=mock_audio_base64))
    context.current_question_index = 5 # This makes it the 5th question

    candidate_transcript = "My final answer."
    mock_answer_analyzer_service.analyze_answer.return_value = Evaluation(
        id=uuid4(), answer_id=uuid4(), score=4.0, feedback="Good final.", confidence=0.9
    )
    mock_scoring_service.record_and_process_score.return_value = AsyncMock()
    mock_scoring_service.calculate_overall_interview_score.return_value = AsyncMock()
    mock_crud_interview.get.return_value = MagicMock(status=InterviewStatus.IN_PROGRESS)
    mock_report_generator_service.generate_final_report.return_value = AsyncMock()

    result = await interview_state_manager_instance.process_candidate_answer(mock_db_session, sample_interview_id, candidate_transcript)

    assert result["interview_completed"] is True
    assert context.interview_completed is True
    assert context.end_time is not None

    mock_scoring_service.calculate_overall_interview_score.assert_called_once()
    mock_crud_interview.update.assert_called_once_with(mock_db_session, db_obj=mock_crud_interview.get.return_value, obj_in={"status": InterviewStatus.COMPLETED})
    mock_report_generator_service.generate_final_report.assert_called_once_with(mock_db_session, context)
    
    # Ensure session is cleaned up after report generation
    assert interview_state_manager_instance.get_interview_context(sample_interview_id) is None
