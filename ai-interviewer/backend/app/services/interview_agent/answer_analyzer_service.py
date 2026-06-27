import logging
import json
from typing import Dict, Any
from uuid import uuid4

from app.schemas.interview_agent.interview_context import InterviewContext, Question, Answer, Evaluation
from app.schemas.interview_agent.prompt import Prompt
from app.services.interview_agent.llm_service import llm_service

logger = logging.getLogger(__name__)

class AnswerAnalyzerService:
    def __init__(self):
        self.llm_service = llm_service

    async def analyze_answer(self, context: InterviewContext, question: Question, answer: Answer) -> Evaluation:
        """
        Analyzes a candidate's answer using an LLM and returns an Evaluation.
        """
        system_message = (
            f"{context.llm_system_prompt} Your task is to analyze a candidate's answer to a technical question. "
            f"Provide a score from 0.0 to 5.0, detailed feedback, identified strengths, weaknesses, "
            f"and suggest topics for follow-up questions. "
            f"Be objective and focus on correctness, depth, and communication."
        )
        user_message = (
            f"Interview Context: The candidate is being interviewed for a {context.interview_topic} {context.interview_type} role. "
            f"Current Candidate Profile: {context.candidate_profile.model_dump_json()}. "
            f"Question: '{question.text}' (Expected Answer: '{question.expected_answer or 'N/A'}'). "
            f"Candidate's Answer: '{answer.transcript}'. "
            f"Provide your analysis in JSON format with keys: 'score', 'feedback', 'confidence' (0.0-1.0), 'strengths' (list), 'weaknesses' (list), 'suggested_follow_up_topics' (list)."
        )

        prompt = Prompt(
            system_message=system_message,
            user_message=user_message,
            history=context.conversation_history, # Provide full conversation history
            model_params={"temperature": 0.5, "max_tokens": 400}
        )

        try:
            llm_response = await self.llm_service.get_chat_completion(prompt)
            evaluation_data = self._parse_llm_evaluation_response(llm_response)

            return Evaluation(
                id=uuid4(),
                answer_id=answer.id,
                score=evaluation_data.get("score", 0.0),
                feedback=evaluation_data.get("feedback", "No feedback provided."),
                confidence=evaluation_data.get("confidence", 0.5),
                strengths=evaluation_data.get("strengths", []),
                weaknesses=evaluation_data.get("weaknesses", []),
                suggested_follow_up_topics=evaluation_data.get("suggested_follow_up_topics", []),
                raw_ai_response=llm_response
            )
        except Exception as e:
            logger.error(f"Error analyzing answer for question '{question.text}': {e}", exc_info=True)
            # Fallback to a generic evaluation
            return Evaluation(
                id=uuid4(),
                answer_id=answer.id,
                score=0.0,
                feedback="Could not analyze answer due to an internal error.",
                confidence=0.0,
                strengths=[],
                weaknesses=["Analysis failed"],
                suggested_follow_up_topics=[],
                raw_ai_response={"error": str(e)}
            )

    def _parse_llm_evaluation_response(self, llm_response: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parses the LLM's raw response to extract evaluation data.
        Assumes LLM returns a JSON string.
        """
        try:
            if isinstance(llm_response, str):
                parsed_response = json.loads(llm_response)
            else:
                parsed_response = llm_response
            
            # Basic validation and default values
            score = parsed_response.get("score")
            if not isinstance(score, (int, float)):
                raise ValueError("LLM response missing valid 'score'.")
            
            feedback = parsed_response.get("feedback")
            if not isinstance(feedback, str):
                raise ValueError("LLM response missing valid 'feedback'.")

            return {
                "score": float(score),
                "feedback": feedback,
                "confidence": float(parsed_response.get("confidence", 0.5)),
                "strengths": parsed_response.get("strengths", []),
                "weaknesses": parsed_response.get("weaknesses", []),
                "suggested_follow_up_topics": parsed_response.get("suggested_follow_up_topics", [])
            }
        except json.JSONDecodeError as e:
            logger.error(f"LLM response is not valid JSON for evaluation: {llm_response}", exc_info=True)
            raise ValueError("LLM response is not valid JSON for evaluation.") from e
        except Exception as e:
            logger.error(f"Failed to parse LLM evaluation response: {llm_response}", exc_info=True)
            raise ValueError("Failed to parse LLM evaluation response.") from e

answer_analyzer_service = AnswerAnalyzerService()
