# AI Code Review Agent

This project is an AI-powered code review agent that analyzes GitHub pull requests. It features a web interface built with FastAPI, an asynchronous task-handling system using Celery and Redis, and an intelligent, multi-step agent built with LangGraph to provide language-specific code analysis.

---

# FEATURES

- Web Interface: A simple and clean UI (served by FastAPI) to submit repository URLs and pull request numbers.
- Asynchronous Processing: Uses Celery and Redis to handle AI analysis in the background, preventing the UI from freezing.
- AI Agent Framework: Utilizes LangGraph to create a multi-step agent that first triages code to identify its language.
- Multi-Language Support: The agent routes code to different "expert" prompts based on the detected language (e.g., Python, JavaScript).
- Professional Logging: All services use Python's logging module for timestamped, "production-ready" logs.

# Limitations :

Model Token Limit: This project uses the free tier of the Groq API (with the llama-3.1-8b-instant model), which has a context limit of around 6,000 tokens. If a pull request's code diff is too large (e.g., 7,000+ tokens), the API will return a 413 Payload Too Large error, and the analysis will fail.

---

# TECH STACK

- Python 3.8+
- Backend API: FastAPI
- AI Agent: LangGraph / LangChain
- AI Model: Groq (Llama 3.1)
- Task Queue: Celery
- Web Server: Uvicorn
- Containerization: Docker (to run Redis)
- Broker / Backend: Redis
- Frontend: HTML, CSS, Vanilla JavaScript
- Python Libraries: requests, python-dotenv, pydantic

---

INSTALLATION AND SETUP
Follow these steps to set up the project on your local machine.

1. Clone Repository

2. Set Up Virtual Environment
   Windows:
   > python -m venv venv
   > .\venv\Scripts\activate

macOS / Linux:

> python3 -m venv venv
> source venv/bin/activate

3. Create requirements.txt
   Run this command once to generate the dependencies file:

   > pip freeze > requirements.txt

4. Install Dependencies
   Install all the required Python libraries from the newly created file:

   > pip install -r requirements.txt

5. Configure Environment Variables
   Create a file named .env in the root of your project directory. Add your Groq API key to this file:

GROQ_API_KEY="your-groq-api-key-goes-here"

---

HOW TO RUN
You must have two separate terminals open to run all parts of this application.

# Terminal 1 : Start the FastAPI Web Server

(with venv active)

> uvicorn main:app --reload

This will host the API and web page at http://127.0.0.1:8000.

# Terminal 2: Start the Celery Worker

(with venv active)

> celery -A celery_worker.celery_app worker --loglevel=info --pool=solo
> This worker is the "AI brain" that will connect to Redis and wait for jobs and where the logs will be available

Once all two services are running, open your web browser and go to http://127.0.0.1:8000/ to use the application.

---

# Example :

1.  repo-url : https://github.com/twbs/bootstrap (JS)
    pr: 41867

2.  repo-url : https://github.com/pallets/flask (Python)
    pr: 5386

3.  repo-url : https://github.com/expressjs/express (JS)
    pr: 5406
