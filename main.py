from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from celery_worker import analyze_pr_task, celery_app 
from fastapi import FastAPI
from pydantic import BaseModel
from celery.result import AsyncResult
from celery_worker import analyze_pr_task 

# Create an instance of the FastAPI application
app = FastAPI()
# 1. Add CORS Middleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  
    allow_credentials=True,
    allow_methods=["*"],  
    allow_headers=["*"],  


app.mount("/static", StaticFiles(directory="static"), name="static")


# 1. the request model 
class PRRequest(BaseModel):
    repo_url: str
    pr_number: int

# 2. the root endpoint
@app.get("/")
async def read_index():
    """Serves the main HTML page."""
    return FileResponse("static/index.html")

# 3. the "analyze-pr" endpoint
@app.post("/analyze-pr")
def start_analysis(request: PRRequest):
    """
    This endpoint accepts a PR and sends it to the Celery
    worker for analysis. It returns a task ID immediately.
    """
    task = analyze_pr_task.delay(request.repo_url, request.pr_number)
    
    # Return the "receipt number" (task ID) to the user.
    return {"task_id": task.id, "status": "pending"}

# 4. the "status" endpoint
@app.get("/status/{task_id}")
def get_task_status(task_id: str):
    """
    This endpoint checks the current status of a task
    (e.g., PENDING, SUCCESS, FAILURE).
    """
    
    task_result = AsyncResult(task_id, app=celery_app) 
    
    return {
        "task_id": task_id,
        "status": task_result.status
    }

# 5. the "results" endpoint
@app.get("/results/{task_id}")
def get_task_results(task_id: str):
    """
    This endpoint retrieves the final results of a
    completed task.
    """
    
    task_result = AsyncResult(task_id, app=celery_app)
    
    # Check if the task is finished
    if not task_result.ready():
        # It's not done, tell the user it's still processing
        return {"task_id": task_id, "status": "processing"}
        
    # Check if the task failed
    if task_result.failed():
        # It failed, return the error message
        return {
            "task_id": task_id,
            "status": "failed",
            "error": str(task_result.result)
        }
            
    # If it's ready AND it didn't fail, it must be a success
    # Return the "result" 
    return {
        "task_id": task_id,
        "status": "completed",
        "results": task_result.result  
    }