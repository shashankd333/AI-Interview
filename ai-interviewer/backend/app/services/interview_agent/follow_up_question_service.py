import logging
import json
from typing import Dict, Any, Optional
from uuid import uuid4

from app.schemas.interview_agent.interview_context import InterviewContext, Question, Answer, Evaluation
from app.schemas.interview_agent.prompt import Prompt
from app.services.interview_agent.llm_service import llm_service

logger = logging.getLogger(__name__)

class FollowUpQuestionService:
    def __init__(self):
        self.llm_service = llm_service

    async def generate_follow_up_question(self, context: InterviewContext, last_question: Question, candidate_answer: Answer, evaluation: Evaluation) -> Question:
        """
        Generates a follow-up question based on the candidate's last answer and its evaluation.
        """
        system_message = (
            f"{context.llm_system_prompt} Your task is to generate a concise follow-up question. "
            f"The candidate is being interviewed for a {context.interview_topic} {context.interview_type} role. "
            f"Consider the previous question, the candidate's answer, and the evaluation feedback. "
            f"Adjust the difficulty based on the evaluation (e.g., if the answer was weak, ask a simpler follow-up or rephrase; if strong, ask a deeper one). "
            f"Focus on the 'suggested_follow_up_topics' from the evaluation if available."
        )
        user_message = (
            f"Previous Question: '{last_question.text}' (Expected Answer: '{last_question.expected_answer or 'N/A'}'). "
            f"Candidate's Answer: '{candidate_answer.transcript}'. "
            f"Evaluation Feedback: '{evaluation.feedback}'. "
            f"Identified Strengths: {', '.join(evaluation.strengths)}. "
            f"Identified Weaknesses: {', '.join(evaluation.weaknesses)}. "
            f"Suggested Follow-up Topics: {', '.join(evaluation.suggested_follow_up_topics or ['None'])}. "
            f"Generate a follow-up question. "
            f"Provide the response in JSON format with keys: 'question_text', 'difficulty_adjustment' (e.g., -1, 0, 1), 'topic', 'sub_topic', 'expected_answer'."
        )

        prompt = Prompt(
            system_message=system_message,
            user_message=user_message,
            history=context.conversation_history, # Pass conversation history for context
            model_params={"temperature": 0.8, "max_tokens": 250}
        )

        try:
            llm_response = await self.llm_service.get_chat_completion(prompt)
            question_data = self._parse_llm_follow_up_response(llm_response)
            
            difficulty_adjustment = question_data.get("difficulty_adjustment", 0)
            new_difficulty = last_question.difficulty + difficulty_adjustment
            new_difficulty = max(1, min(5, new_difficulty)) # Clamp difficulty between 1 and 5

            return Question(
                id=uuid4(),
                text=question_data.get("question_text", "Can you elaborate on that?"),
                type=last_question.type, # Keep same type as previous question
                difficulty=new_difficulty,
                topic=question_data.get("topic", last_question.topic),
                sub_topic=question_data.get("sub_topic", last_question.sub_topic),
                expected_answer=question_data.get("expected_answer"),
                metadata={"llm_response": llm_response, "difficulty_adjustment": difficulty_adjustment}
            )
        except Exception as e:
            logger.error(f"Error generating follow-up question for '{last_question.text}': {e}", exc_info=True)
            # Fallback to a generic follow-up
            return Question(
                id=uuid4(),
                text="Can you elaborate further on your previous point?",
                type=last_question.type,
                difficulty=last_question.difficulty,
                topic=last_question.topic,
                sub_topic=last_question.sub_topic,
                expected_answer="Further details on the previous answer.",
                metadata={"error": str(e)}
            )

    def _parse_llm_follow_up_response(self, llm_response: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parses the LLM's raw response to extract follow-up question data.
        Assumes LLM returns a JSON string.
        """
        try:
            if isinstance(llm_response, str):
                parsed_response = json.loads(llm_response)
            else:
                parsed_response = llm_response
            
            question_text = parsed_response.get("question_text")
            if not question_text:
                raise ValueError("LLM response missing 'question_text'.")
            
            return {
                "question_text": question_text,
                "difficulty_adjustment": parsed_response.get("difficulty_adjustment", 0),
                "topic": parsed_response.get("topic"),
                "sub_topic": parsed_response.get("sub_topic"),
                "expected_answer": parsed_response.get("expected_answer")
            }
        except json.JSONDecodeError as e:
            logger.error(f"LLM response is not valid JSON for follow-up: {llm_response}", exc_info=True)
            raise ValueError("LLM response is not valid JSON for follow-up.") from e
        except Exception as e:
            logger.error(f"Failed to parse LLM follow-up response: {llm_response}", exc_info=True)
            raise ValueError("Failed to parse LLM follow-up response.") from e

follow_up_question_service = FollowUpQuestionService()
