import logging
from typing import List, Dict, Any

from app.schemas.interview_agent.interview_context import InterviewContext, Evaluation, CandidateProfile, Question

logger = logging.getLogger(__name__)

class CandidateProfilerService:
    def __init__(self):
        pass

    def update_candidate_profile(self, context: InterviewContext, question: Question, evaluation: Evaluation):
        """
        Updates the candidate's profile based on the latest question and evaluation.
        """
        profile = context.candidate_profile

        # Update strengths and weaknesses
        profile.strengths.extend(evaluation.strengths)
        profile.weaknesses.extend(evaluation.weaknesses)
        profile.strengths = list(set(profile.strengths)) # Remove duplicates
        profile.weaknesses = list(set(profile.weaknesses)) # Remove duplicates

        # Update topics covered and mastered
        topic = question.topic
        sub_topic = question.sub_topic

        # Increment count for topic covered
        profile.topics_covered[topic] = profile.topics_covered.get(topic, 0) + 1
        if sub_topic:
            profile.topics_covered[f"{topic}.{sub_topic}"] = profile.topics_covered.get(f"{topic}.{sub_topic}", 0) + 1

        # Update topic mastery (simple average for now)
        # This could be more sophisticated, e.g., weighted average, decay
        if topic not in profile.topics_mastered:
            profile.topics_mastered[topic] = evaluation.score
        else:
            profile.topics_mastered[topic] = (profile.topics_mastered[topic] + evaluation.score) / 2

        if sub_topic:
            full_topic_key = f"{topic}.{sub_topic}"
            if full_topic_key not in profile.topics_mastered:
                profile.topics_mastered[full_topic_key] = evaluation.score
            else:
                profile.topics_mastered[full_topic_key] = (profile.topics_mastered[full_topic_key] + evaluation.score) / 2

        # Recalculate overall score estimates (simple average of all evaluations for now)
        if context.evaluations:
            all_scores = [e.score for e in context.evaluations]
            profile.overall_score_estimate = sum(all_scores) / len(all_scores)
            
            # Placeholder for communication and confidence scores
            # These would ideally come from LLM evaluation or specific metrics
            profile.communication_score_estimate = profile.overall_score_estimate # Mock for now
            profile.confidence_score_estimate = profile.overall_score_estimate # Mock for now
            profile.technical_depth_estimate = profile.overall_score_estimate # Mock for now

        logger.debug(f"Candidate profile updated for session {context.session_id}: {profile.model_dump_json()}")

candidate_profiler_service = CandidateProfilerService()
