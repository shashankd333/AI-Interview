import pytest
import asyncio
from unittest.mock import AsyncMock, patch
from app.services.interview_agent.llm_service import LLMService
from app.schemas.interview_agent.prompt import Prompt
from app.core.config import settings

@pytest.fixture
def llm_service_instance():
    """Fixture to provide an instance of LLMService."""
    # Temporarily unset API key to ensure mock behavior
    original_api_key = settings.OPENAI_API_KEY
    settings.OPENAI_API_KEY = None
    service = LLMService()
    settings.OPENAI_API_KEY = original_api_key # Restore
    return service

@pytest.mark.asyncio
async def test_get_chat_completion_mocked_question(llm_service_instance):
    """
    Test get_chat_completion returns a mocked question response when API key is not set.
    """
    prompt = Prompt(
        system_message="You are an AI interviewer.",
        user_message="Generate a question about Java.",
        model_params={}
    )
    response = await llm_service_instance.get_chat_completion(prompt)
    assert "question_text" in response
    assert response["question_text"] == "What is the difference between a process and a thread?"

@pytest.mark.asyncio
async def test_get_chat_completion_mocked_evaluation(llm_service_instance):
    """
    Test get_chat_completion returns a mocked evaluation response when API key is not set.
    """
    prompt = Prompt(
        system_message="You are an AI evaluator.",
        user_message="Evaluate the answer: 'DI is good.'",
        model_params={}
    )
    response = await llm_service_instance.get_chat_completion(prompt)
    assert "score" in response
    assert response["score"] == 4.0
    assert "feedback" in response

@pytest.mark.asyncio
async def test_get_chat_completion_mocked_follow_up(llm_service_instance):
    """
    Test get_chat_completion returns a mocked follow-up response when API key is not set.
    """
    prompt = Prompt(
        system_message="You are an AI interviewer.",
        user_message="Generate a follow-up question.",
        model_params={}
    )
    response = await llm_service_instance.get_chat_completion(prompt)
    assert "follow_up_question_text" in response
    assert response["follow_up_question_text"] == "Can you explain how thread synchronization is achieved in Java?"

@pytest.mark.asyncio
async def test_get_chat_completion_mocked_report(llm_service_instance):
    """
    Test get_chat_completion returns a mocked report response when API key is not set.
    """
    prompt = Prompt(
        system_message="You are an AI report generator.",
        user_message="Generate a final report.",
        model_params={}
    )
    response = await llm_service_instance.get_chat_completion(prompt)
    assert "overall_score" in response
    assert response["overall_score"] == 3.8
    assert "summary" in response

@pytest.mark.asyncio
async def test_get_chat_completion_actual_api_call_placeholder():
    """
    Placeholder for testing actual LLM API calls.
    This test would require a valid API key and potentially a mock for the external LLM client.
    """
    # To run this, you would need to set settings.OPENAI_API_KEY to a valid key
    # and potentially mock the actual OpenAI client if you don't want to hit the real API.
    # For example:
    # with patch('app.services.interview_agent.llm_service.OpenAI') as MockOpenAI:
    #     mock_client_instance = MockOpenAI.return_value
    #     mock_client_instance.chat.completions.create.return_value = AsyncMock(
    #         return_value=MockResponse(choices=[MockChoice(message=MockMessage(content='{"question_text": "Real question"}'))])
    #     )
    #     settings.OPENAI_API_KEY = "sk-test-key"
    #     service = LLMService()
    #     prompt = Prompt(system_message="sys", user_message="user")
    #     response = await service.get_chat_completion(prompt)
    #     assert "question_text" in response
    #     assert response["question_text"] == "Real question"
    pass
