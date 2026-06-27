# Use a lightweight Python image
FROM python:3.12-slim-bookworm

# Set environment variables for Python to not buffer stdout/stderr and not write .pyc files
ENV PYTHONUNBUFFERED 1
ENV PYTHONDONTWRITEBYTECODE 1

# Set the working directory in the container
WORKDIR /app

# Install system dependencies required for some Python packages (e.g., for faster-whisper, piper-tts)
# This might need to be adjusted based on specific model requirements or other libraries.
# For example, if you use PyAudio for live mic input, you'd need portaudio-dev.
RUN apt-get update && apt-get install -y \
    git \
    build-essential \
    ffmpeg \
    libsndfile1 \
    # Clean up apt cache to reduce image size
    && rm -rf /var/lib/apt/lists/*

# Copy the requirements file and install Python dependencies
COPY requirements.txt .
# Install Gunicorn and Uvicorn here, along with other dependencies
RUN pip install --no-cache-dir -r requirements.txt gunicorn

# Copy the rest of the application code
COPY app ./app
COPY alembic.ini .
# Note: .env file should be provided by user, not copied from .env.example

# Create the static directory for TTS audio files
RUN mkdir -p app/static/audio

# Expose the port that FastAPI will run on
EXPOSE 8000

# Command to run the application using Gunicorn with Uvicorn workers
# The number of workers can be configured via WEB_CONCURRENCY environment variable
# The number of Uvicorn workers per Gunicorn process can be configured via UVICORN_WORKERS
# This setup allows for better process management and concurrency in production.
CMD gunicorn app.main:app --bind 0.0.0.0:8000 --worker-class uvicorn.workers.UvicornWorker --workers ${WEB_CONCURRENCY:-4}
