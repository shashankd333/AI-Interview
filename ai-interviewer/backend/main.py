from fastapi import FastAPI, UploadFile, File, HTTPException, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles # New import
from pydantic import BaseModel
from typing import Optional
import os
import shutil

from .interview_engine import InterviewAgent, InterviewSession
from .text_to_speech_service import TextToSpeechService # New import

# Initialize FastAPI app
app = FastAPI()

# Mount static files directory for serving audio
# Ensure this path matches the output_dir in TextToSpeechService
STATIC_DIR = "ai-interviewer/backend/static" # Relative to project root
AUDIO_DIR = os.path.join(STATIC_DIR, "audio") # Full path for audio files

if not os.path.exists(AUDIO_DIR):
    os.makedirs(AUDIO_DIR)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# Initialize the InterviewAgent
interview_agent = InterviewAgent()

# --- Pydantic Models ---
class InterviewStartRequest(BaseModel):
    candidate_name: str

class InterviewStartResponse(BaseModel):
    session_id: str
    first_question_text: str
    first_question_audio_url: Optional[str] # New field

class InterviewAnswerResponse(BaseModel):
    transcript: str
    evaluation: dict
    next_question_text: str
    next_question_audio_url: Optional[str] # New field
    interview_completed: bool

# --- FastAPI Endpoints ---

@app.get("/")
async def read_root():
    return {"message": "Welcome to the AI Interview Simulator Backend!"}

@app.post("/interview/start", response_model=InterviewStartResponse)
async def start_interview(request: InterviewStartRequest):
    """
    Starts a new interview session for a given candidate and returns the first question.
    """
    session = interview_agent.start_interview_session(request.candidate_name)
    first_question_data = session.get_current_question() # This now returns a dict
    
    audio_url = None
    if first_question_data["audio_path"]:
        # Construct the URL for the audio file
        audio_url = f"/static/audio/{os.path.basename(first_question_data['audio_path'])}"

    return InterviewStartResponse(
        session_id=session.session_id,
        first_question_text=first_question_data["text"],
        first_question_audio_url=audio_url
    )

@app.post("/interview/{session_id}/submit_answer", response_model=InterviewAnswerResponse)
async def submit_answer(session_id: str, audio_file: UploadFile = File(...)):
    """
    Receives an audio file as a candidate's answer, transcribes it, evaluates it,
    and returns the next question.
    """
    session = interview_agent.get_session(session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")
    if session.interview_completed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Interview already completed.")

    # Create a temporary file to save the uploaded audio
    # Ensure the temp directory exists, or use a more robust temp file solution
    temp_dir = "temp_uploads"
    if not os.path.exists(temp_dir):
        os.makedirs(temp_dir)
    
    temp_audio_path = os.path.join(temp_dir, f"temp_audio_{session_id}_{audio_file.filename}")
    
    try:
        with open(temp_audio_path, "wb") as buffer:
            shutil.copyfileobj(audio_file.file, buffer)

        # Process the audio file through the InterviewAgent
        result = await interview_agent.process_candidate_audio_answer(session_id, temp_audio_path)

        next_question_audio_url = None
        if result["next_question_audio_url"]:
            # Construct the URL for the next question's audio file
            next_question_audio_url = f"/static/audio/{os.path.basename(result['next_question_audio_url'])}"

        return InterviewAnswerResponse(
            transcript=result["transcript"],
            evaluation=result["evaluation"],
            next_question_text=result["next_question_text"],
            next_question_audio_url=next_question_audio_url,
            interview_completed=result["interview_completed"]
        )
    except Exception as e:
        print(f"Error processing answer: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
    finally:
        # Clean up the temporary audio file
        if os.path.exists(temp_audio_path):
            os.remove(temp_audio_path)

# To run this FastAPI application, save the file and then run from your terminal:
# uvicorn ai-interviewer.backend.main:app --reload
# (Make sure you are in the directory C:/Users/Admin/PycharmProjects/PythonProject/ or adjust the path)
