import os
import logging 
from dotenv import load_dotenv
load_dotenv()

# Configure logging 
log = logging.getLogger(__name__) 
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

log.info(f"--- CELERY KEY CHECK: GROQ_KEY STATUS: {bool(os.environ.get('GROQ_API_KEY'))} ---") # <--- CHANGED TO log.info

from celery import Celery
from reviewer import run_ai_code_review

celery_app = Celery(
    "tasks",
    broker="redis://localhost:6379/0",
    backend="redis://localhost:6379/0"
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)

# 2. the *UPGRADED* task
@celery_app.task(name="tasks.analyze_pr")
def analyze_pr_task(repo_url, pr_number):
    """
    The main asynchronous task to analyze a pull request.
    It now calls the LangGraph agent to do all the work.
    """
    
    log.warning(f"--- TASK RECEIVED: Analyzing {repo_url}, PR #{pr_number} ---")

    analysis_result = run_ai_code_review(repo_url, pr_number)

    log.warning(f"--- TASK COMPLETE ---")
    return analysis_result