import logging
import json
import random
from typing import Dict, Any, Optional
from uuid import uuid4

from app.schemas.interview_agent.interview_context import InterviewContext, Question
from app.schemas.interview_agent.prompt import Prompt
from app.services.interview_agent.llm_service import llm_service

logger = logging.getLogger(__name__)

# ============ 20+ INTERVIEW QUESTIONS ============
HARDCODED_QUESTIONS = {
    "behavioral": [
        {
            "question_text": "Tell me about yourself. What's your background and professional experience?",
            "difficulty": 1,
            "topic": "General",
            "sub_topic": "Introduction",
            "expected_answer": "Candidate's career background and key experience"
        },
        {
            "question_text": "Tell me about a time you had to debug a complex problem. How did you approach it?",
            "difficulty": 3,
            "topic": "Problem-Solving",
            "sub_topic": "Debugging",
            "expected_answer": "Structured debugging approach, tools used, resolution"
        },
        {
            "question_text": "Tell me about a time you failed and what you learned from it.",
            "difficulty": 3,
            "topic": "Learning",
            "sub_topic": "Failures",
            "expected_answer": "Specific failure, learning outcome, application of lesson"
        },
        {
            "question_text": "How do you stay updated with the latest technologies and programming trends?",
            "difficulty": 2,
            "topic": "Professional Development",
            "sub_topic": "Continuous Learning",
            "expected_answer": "Learning resources, blogs, courses, communities"
        },
        {
            "question_text": "Tell me about your experience with teamwork. How do you handle working in a team?",
            "difficulty": 2,
            "topic": "Teamwork",
            "sub_topic": "Collaboration",
            "expected_answer": "Team experiences, collaboration examples, communication"
        },
        {
            "question_text": "Describe a successful project you led. What was your role?",
            "difficulty": 3,
            "topic": "Leadership",
            "sub_topic": "Project Management",
            "expected_answer": "Project scope, leadership role, outcomes achieved"
        },
        {
            "question_text": "How do you handle conflicts with team members?",
            "difficulty": 2,
            "topic": "Interpersonal",
            "sub_topic": "Conflict Resolution",
            "expected_answer": "Communication, conflict resolution approach"
        },
        {
            "question_text": "What motivates you in your work?",
            "difficulty": 1,
            "topic": "Motivation",
            "sub_topic": "Career Goals",
            "expected_answer": "Personal motivators and career aspirations"
        },
        {
            "question_text": "Where do you see yourself in 5 years?",
            "difficulty": 1,
            "topic": "Career Planning",
            "sub_topic": "Growth",
            "expected_answer": "Career aspirations and growth plans"
        },
        {
            "question_text": "Tell me about a time you improved your code quality or system architecture.",
            "difficulty": 3,
            "topic": "Code Quality",
            "sub_topic": "Improvement",
            "expected_answer": "Specific improvements, metrics, tools used"
        }
    ],
    "technical": [
        {
            "question_text": "What are your strongest technical skills?",
            "difficulty": 1,
            "topic": "Technical Skills",
            "sub_topic": "Core Competencies",
            "expected_answer": "List of strong technical skills with examples"
        },
        {
            "question_text": "Describe your experience with Python. What projects have you built?",
            "difficulty": 2,
            "topic": "Python",
            "sub_topic": "Programming Languages",
            "expected_answer": "Python projects, frameworks used, complexity"
        },
        {
            "question_text": "SQL vs NoSQL - when would you use each? Can you explain the differences?",
            "difficulty": 3,
            "topic": "Databases",
            "sub_topic": "Database Design",
            "expected_answer": "Comparison of SQL and NoSQL with use cases"
        },
        {
            "question_text": "How do you approach writing clean and maintainable code?",
            "difficulty": 2,
            "topic": "Code Quality",
            "sub_topic": "Best Practices",
            "expected_answer": "Code standards, design patterns, conventions"
        },
        {
            "question_text": "Describe your experience with version control systems like Git.",
            "difficulty": 2,
            "topic": "Git",
            "sub_topic": "Version Control",
            "expected_answer": "Git workflow, branching strategy, collaboration"
        },
        {
            "question_text": "What testing strategies do you use? Unit, integration, or both?",
            "difficulty": 2,
            "topic": "Testing",
            "sub_topic": "Quality Assurance",
            "expected_answer": "Testing approach, coverage targets, tools used"
        },
        {
            "question_text": "Describe your experience designing or integrating APIs.",
            "difficulty": 3,
            "topic": "APIs",
            "sub_topic": "API Design",
            "expected_answer": "API design experience, REST principles, authentication"
        },
        {
            "question_text": "What is your experience with cloud platforms like AWS, GCP, or Azure?",
            "difficulty": 3,
            "topic": "Cloud",
            "sub_topic": "Cloud Services",
            "expected_answer": "Cloud services used, deployment experience, security"
        },
        {
            "question_text": "Tell me about your CI/CD pipeline experience.",
            "difficulty": 3,
            "topic": "DevOps",
            "sub_topic": "CI/CD",
            "expected_answer": "Pipeline tools, automation, deployment frequency"
        },
        {
            "question_text": "How do you optimize code and database performance?",
            "difficulty": 3,
            "topic": "Performance",
            "sub_topic": "Optimization",
            "expected_answer": "Profiling tools, optimization techniques, metrics"
        }
    ]
}

# Follow-up questions mapped to primary questions
FOLLOWUP_QUESTIONS = {
    "Tell me about yourself": [
        "What's your biggest achievement so far?",
        "What was your most challenging project?"
    ],
    "Describe your experience with Python": [
        "Have you worked with async programming in Python?",
        "What frameworks like FastAPI or Django have you used?",
        "What OOP principles do you follow?"
    ],
    "Tell me about a time you had to debug": [
        "What tools did you use for debugging?",
        "How long did it take to resolve?",
        "How do you prevent similar issues?"
    ],
    "SQL vs NoSQL": [
        "How do you handle database optimization and indexing?",
        "What about data consistency and transactions?",
        "Can you design a schema for a real-world scenario?"
    ],
    "Describe your CI/CD pipeline": [
        "How do you handle deployment failures?",
        "What's your rollback strategy?",
        "What's your deployment frequency?"
    ],
    "Tell me about your testing strategies": [
        "What's your target code coverage?",
        "How do you test edge cases?",
        "Do you write integration tests?"
    ],
    "How do you optimize code": [
        "Can you give a specific example with metrics?",
        "How do you monitor performance in production?",
        "What was the performance improvement percentage?"
    ]
}

class QuestionGeneratorService:
    def __init__(self):
        self.llm_service = llm_service

    async def generate_initial_question(self, context: InterviewContext) -> Question:
        """
        Generates the first question for a new interview session.
        """
        system_message = context.llm_system_prompt
        focus_skills = ", ".join(context.focus_skills) if context.focus_skills else "the core skill area"
        resume_hint = f" Resume summary: {context.resume_summary}." if context.resume_summary else ""
        description_hint = f" Candidate background: {context.candidate_description}." if context.candidate_description else ""
        user_message = (
            f"You are an AI interviewer. The candidate is being interviewed for a {context.interview_topic} "
            f"{context.interview_type} role. "
            f"The interview focus skills are: {focus_skills}. "
            f"Generate an initial interview question with a difficulty level of {context.target_difficulty}/5. "
            f"The question must stay within {context.interview_topic} and the provided focus skills. "
            f"Avoid broad general interview questions unrelated to this skill area.{resume_hint}{description_hint} "
            f"Provide the response in JSON format with keys: 'question_text', 'difficulty', 'topic', 'sub_topic', 'expected_answer'."
        )

        prompt = Prompt(
            system_message=system_message,
            user_message=user_message,
            model_params={"temperature": 0.7, "max_tokens": 200}
        )

        try:
            llm_response = await self.llm_service.get_chat_completion(prompt)
            question_data = self._parse_llm_question_response(llm_response)
            
            return Question(
                id=uuid4(),
                text=question_data.get("question_text", "Could you tell me about your experience?"),
                type=context.interview_type, # Default to interview_type
                difficulty=question_data.get("difficulty", context.target_difficulty),
                topic=question_data.get("topic", context.interview_topic),
                sub_topic=question_data.get("sub_topic"),
                expected_answer=question_data.get("expected_answer"),
                metadata={"llm_response": llm_response}
            )
        except Exception as e:
            logger.error(f"Error generating initial question: {e}", exc_info=True)
            # Fallback to a generic question
            return Question(
                id=uuid4(),
                text=f"Could you tell me about your experience with {context.interview_topic}?",
                type=context.interview_type,
                difficulty=context.target_difficulty,
                topic=context.interview_topic,
                sub_topic="General",
                expected_answer="Candidate's general experience.",
                metadata={"error": str(e)}
            )

    async def generate_question_set(self, context: InterviewContext, total_questions: int = 5) -> list[Question]:
        """
        Prepare a user-specific list of interview questions to ask one by one.
        """
        system_message = (
            f"{context.llm_system_prompt} Build an interview plan with exactly {total_questions} questions. "
            "Questions must stay strictly within the requested skill domain and candidate context."
        )

        focus_skills = ", ".join(context.focus_skills) if context.focus_skills else context.interview_topic
        user_message = (
            f"Candidate context: topic={context.interview_topic}, type={context.interview_type}, "
            f"difficulty={context.target_difficulty}/5. "
            f"Focus skills: {focus_skills}. "
            f"Description: {context.candidate_description or 'N/A'}. "
            f"Resume summary: {context.resume_summary or 'N/A'}. "
            "Return strict JSON: {'questions': [{'question_text': str, 'difficulty': int, 'topic': str, "
            "'sub_topic': str|null, 'expected_answer': str|null}]}"
        )

        prompt = Prompt(
            system_message=system_message,
            user_message=user_message,
            model_params={"temperature": 0.4, "max_tokens": 900},
        )

        try:
            llm_response = await self.llm_service.get_chat_completion(prompt)
            parsed = json.loads(llm_response) if isinstance(llm_response, str) else llm_response
            questions = parsed.get("questions", []) if isinstance(parsed, dict) else []

            prepared: list[Question] = []
            for idx, item in enumerate(questions[:total_questions]):
                if not isinstance(item, dict) or not item.get("question_text"):
                    continue
                difficulty = int(item.get("difficulty", context.target_difficulty))
                difficulty = max(1, min(5, difficulty))
                prepared.append(
                    Question(
                        id=uuid4(),
                        text=item.get("question_text"),
                        type=context.interview_type,
                        difficulty=difficulty,
                        topic=item.get("topic") or context.interview_topic,
                        sub_topic=item.get("sub_topic"),
                        expected_answer=item.get("expected_answer"),
                        metadata={"source": "prepared_set", "index": idx},
                    )
                )

            if prepared:
                return prepared
        except Exception as e:
            logger.error(f"Error preparing question set: {e}", exc_info=True)

        # Fallback plan if LLM response fails.
        fallback: list[Question] = []
        for idx in range(total_questions):
            fallback.append(
                Question(
                    id=uuid4(),
                    text=f"Question {idx + 1}: Explain your practical experience with {context.interview_topic}.",
                    type=context.interview_type,
                    difficulty=max(1, min(5, context.target_difficulty + (idx // 2))),
                    topic=context.interview_topic,
                    sub_topic=None,
                    expected_answer="Candidate describes implementation-level experience.",
                    metadata={"source": "fallback_set", "index": idx},
                )
            )
        return fallback

    async def generate_follow_up_question(self, context: InterviewContext, last_question: Question, candidate_answer: str, evaluation_feedback: str) -> Question:
        """
        Generates a follow-up question based on the candidate's last answer and evaluation.
        """
        system_message = context.llm_system_prompt
        user_message = (
            f"The previous question was: '{last_question.text}'. "
            f"The candidate's answer was: '{candidate_answer}'. "
            f"The evaluation feedback was: '{evaluation_feedback}'. "
            f"Based on this, generate a concise follow-up question. "
            f"Consider the candidate's current profile and the interview topic '{context.interview_topic}'. "
            f"You can adjust the difficulty slightly based on the answer. "
            f"Provide the response in JSON format with keys: 'question_text', 'difficulty', 'topic', 'sub_topic', 'expected_answer', 'difficulty_adjustment' (e.g., -1, 0, 1)."
        )

        prompt = Prompt(
            system_message=system_message,
            user_message=user_message,
            history=context.conversation_history, # Pass conversation history for context
            model_params={"temperature": 0.8, "max_tokens": 250}
        )

        try:
            llm_response = await self.llm_service.get_chat_completion(prompt)
            question_data = self._parse_llm_question_response(llm_response)
            
            new_difficulty = last_question.difficulty + question_data.get("difficulty_adjustment", 0)
            new_difficulty = max(1, min(5, new_difficulty)) # Clamp difficulty between 1 and 5

            return Question(
                id=uuid4(),
                text=question_data.get("question_text", "Can you elaborate on that?"),
                type=last_question.type,
                difficulty=question_data.get("difficulty", new_difficulty),
                topic=question_data.get("topic", last_question.topic),
                sub_topic=question_data.get("sub_topic", last_question.sub_topic),
                expected_answer=question_data.get("expected_answer"),
                metadata={"llm_response": llm_response}
            )
        except Exception as e:
            logger.error(f"Error generating follow-up question: {e}", exc_info=True)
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

    def _parse_llm_question_response(self, llm_response: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parses the LLM's raw response to extract question data.
        Assumes LLM returns a JSON string.
        """
        try:
            # If LLM returns a string that needs parsing
            if isinstance(llm_response, str):
                parsed_response = json.loads(llm_response)
            else: # If LLM already returns a dict (e.g., mock)
                parsed_response = llm_response
            
            # Basic validation and default values
            question_text = parsed_response.get("question_text")
            if not question_text:
                raise ValueError("LLM response missing 'question_text'.")
            
            return {
                "question_text": question_text,
                "difficulty": parsed_response.get("difficulty"),
                "topic": parsed_response.get("topic"),
                "sub_topic": parsed_response.get("sub_topic"),
                "expected_answer": parsed_response.get("expected_answer"),
                "difficulty_adjustment": parsed_response.get("difficulty_adjustment", 0)
            }
        except json.JSONDecodeError as e:
            logger.error(f"LLM response is not valid JSON: {llm_response}", exc_info=True)
            raise ValueError("LLM response is not valid JSON.") from e
        except Exception as e:
            logger.error(f"Failed to parse LLM question response: {llm_response}", exc_info=True)
            raise ValueError("Failed to parse LLM question response.") from e

    # ============ NEW METHODS FOR MOCK INTERVIEW ============

    def get_greeting_message(self, candidate_name: str) -> str:
        """
        Generate personalized greeting for the candidate
        """
        return (
            f"👋 Hello {candidate_name}! Welcome to our mock interview. "
            f"We're excited to learn more about your background and skills. "
            f"Let's start with our first question. Take your time to provide thoughtful answers. "
            f"We may ask follow-up questions to dive deeper. Ready? Let's begin!"
        )

    def get_first_question(self) -> dict:
        """
        Get the first question (Tell me about yourself)
        """
        question = {
            "question_text": "Tell me about yourself. What's your background and professional experience?",
            "difficulty": 1,
            "topic": "General",
            "sub_topic": "Introduction",
            "expected_answer": "Candidate's career background and key experience",
            "is_first": True,
            "order": 1,
            "total_questions": 20
        }
        return question

    def get_next_question(self, question_index: int = 1) -> dict:
        """
        Get next question from hard-coded list (non-first questions)
        """
        # Skip the first question as it's handled separately
        all_questions = HARDCODED_QUESTIONS["behavioral"][1:] + HARDCODED_QUESTIONS["technical"]

        if question_index < len(all_questions):
            question_data = all_questions[question_index]
            return {
                **question_data,
                "order": question_index + 1,
                "total_questions": len(all_questions) + 1  # +1 for first question
            }

        return None

    def get_follow_up_for_question(self, question_text: str) -> Optional[str]:
        """
        Get a follow-up question for a given primary question
        50% chance to return a follow-up, 50% chance to return None (move to next question)
        """
        # Check if this question has follow-ups
        for q_key, follow_ups in FOLLOWUP_QUESTIONS.items():
            if q_key.lower() in question_text.lower():
                # 50% chance to ask follow-up
                if random.random() < 0.5:
                    return random.choice(follow_ups)
                break

        return None

    def get_all_questions_list(self) -> list:
        """
        Get all 20+ questions for the interview
        """
        all_q = []

        # Add first question
        all_q.append({
            "order": 1,
            "question": "Tell me about yourself. What's your background and professional experience?",
            "type": "behavioral"
        })

        # Add remaining behavioral questions
        for i, q in enumerate(HARDCODED_QUESTIONS["behavioral"][1:], start=2):
            all_q.append({
                "order": i,
                "question": q["question_text"],
                "type": "behavioral"
            })

        # Add technical questions
        for i, q in enumerate(HARDCODED_QUESTIONS["technical"], start=len(all_q) + 1):
            all_q.append({
                "order": i,
                "question": q["question_text"],
                "type": "technical"
            })

        return all_q

question_generator_service = QuestionGeneratorService()
