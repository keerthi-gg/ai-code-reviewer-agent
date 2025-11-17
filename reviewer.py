import os
import json
import logging 
from typing import TypedDict, List, Dict, Any
from langgraph.graph import StateGraph, END
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field
from langchain_groq import ChatGroq
import requests #GitHub Fetcher

Configure logging
log = logging.getLogger(__name__) 
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

# 1. DEFINING AI MODELS
llm = ChatGroq(
    model="llama-3.1-8b-instant", # model name
    temperature=0,
    api_key=os.environ.get("GROQ_API_KEY")
)


# 2. DEFINE THE STATE OF THE AGENT

class AgentState(TypedDict):
    """The state of our agent."""
    repo_url: str
    pr_number: int
    diff_text: str
    language: str
    analysis_result: dict
    error_message: str

# 3. DEFINING THE STEPS OF THE AGENT

def fetch_pr_diff(state: AgentState) -> AgentState:
    """Node 1: Fetches the code diff from GitHub."""
    log.info("--- AGENT STEP: Fetching Diff ---") 
    repo_url = state["repo_url"]
    pr_number = state["pr_number"]
    
    try:
        owner_repo = repo_url.split("github.com/")[1]
        api_url = f"https://api.github.com/repos/{owner_repo}/pulls/{pr_number}"

        headers = {
            "Accept": "application/vnd.github.v3.diff",
            "X-GitHub-Api-Version": "2022-11-28"
        }
        github_token = os.environ.get("GITHUB_TOKEN")
        if github_token:
            headers["Authorization"] = f"Bearer {github_token}"

        response = requests.get(api_url, headers=headers)
        response.raise_for_status()
        
        state["diff_text"] = response.text
        return state
    except Exception as e:
        log.error(f"ERROR fetching diff: {e}") 
        state["error_message"] = f"Failed to fetch PR diff: {e}"
        return state

def triage_code(state: AgentState) -> AgentState:
    """Node 2: Analyzes the diff to find the programming language."""
    log.info("--- AGENT STEP: Triaging Code ---") 
    if state.get("error_message"): return state

    class Triage(BaseModel):
        language: str = Field(description="The primary programming language detected in the diff (e.g., 'python', 'javascript', 'typescript', 'other', 'documentation')")

    structured_llm = llm.with_structured_output(Triage)
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are an expert at analyzing git diffs. Identify the primary programming language."),
        ("user", "Analyze this diff and tell me the language:\n\n{diff}")
    ])
    
    chain = prompt | structured_llm
    
    try:
        result = chain.invoke({"diff": state["diff_text"]})
        state["language"] = result.language
        log.info(f"--- AGENT: Detected language: {result.language} ---") 
        return state
    except Exception as e:
        log.error(f"ERROR triaging code: {e}") 
        state["error_message"] = f"AI failed to triage code: {e}"
        return state

def expert_code_review(state: AgentState) -> AgentState:
    """Node 3: Performs the expert review based on the language."""
    log.info("--- AGENT STEP: Expert Review ---") 
    if state.get("error_message"): return state

    language = state.get("language", "generic")
    
    if language == "javascript" or language == "typescript":
        expert_prompt = "You are an expert JavaScript/TypeScript developer. Pay close attention to async, promises, and framework best practices."
    elif language == "python":
        expert_prompt = "You are an expert Python developer. Pay close attention to PEP8, list comprehensions, and error handling."
    else:
        expert_prompt = "You are an expert code reviewer for all languages."

    # SYSTEM PROMPT
    SYSTEM_PROMPT = f"""
{expert_prompt}

Your task is to analyze this diff and provide code review feedback.
Be concise and to the point. Your descriptions and suggestions should be short and actionable.

You MUST respond ONLY with a JSON object in the following format.
Do not write *any* other text before or after the JSON.

{{{{
    "files": [
        {{{{
            "name": "path/to/file.py",
            "issues": [
                {{{{
                    "type": "bug",
                    "line": 15,
                    "description": "A **brief, 1-2 sentence** description of the bug.",
                    "suggestion": "A **short, actionable** suggestion for the fix."
                }}}}
            ]
        }}}}
    ],
    "summary": {{{{
        "total_files": 1,
        "total_issues": 2,
        "critical_issues": 1
    }}}}
}}}}
"""
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("user", "Here is the code diff to review:\n\n{diff}")
    ])
    
    chain = prompt | llm
    
    try:
        ai_response_string = chain.invoke({"diff": state["diff_text"]}).content
        
        if ai_response_string.startswith("```json"):
            ai_response_string = ai_response_string[7:-3].strip()
            
        result_json = json.loads(ai_response_string)
        state["analysis_result"] = result_json
        return state
    except Exception as e:
        log.error(f"ERROR during AI review: {e}") 
        state["error_message"] = f"AI failed to produce valid JSON review: {e}"
        return state

def handle_error(state: AgentState) -> AgentState:
    """Node 4: A final step to format any errors that occurred."""
    log.warning("--- AGENT STEP: Handling Error ---") 
    error = state.get("error_message", "Unknown error")
    state["analysis_result"] = {
        "status": "error",
        "message": error
    }
    return state


# 4. DEFINE THE "GRAPH" (THE AGENT'S WORKFLOW)

def decide_next_step(state: AgentState) -> str:
    """Checks if an error occurred. If so, go to the error handler."""
    if state.get("error_message"):
        return "handle_error"
    else:
        return "continue"

workflow = StateGraph(AgentState)
workflow.add_node("fetch_pr_diff", fetch_pr_diff)
workflow.add_node("triage_code", triage_code)
workflow.add_node("expert_code_review", expert_code_review)
workflow.add_node("handle_error", handle_error)
workflow.set_entry_point("fetch_pr_diff")
workflow.add_conditional_edges(
    "fetch_pr_diff",
    decide_next_step,
    {"continue": "triage_code", "handle_error": "handle_error"}
)
workflow.add_conditional_edges(
    "triage_code",
    decide_next_step,
    {"continue": "expert_code_review", "handle_error": "handle_error"}
)
workflow.add_conditional_edges(
    "expert_code_review",
    decide_next_step,
    {"continue": END, "handle_error": "handle_error"}
)
workflow.add_edge("handle_error", END)
agent_app = workflow.compile()


 #5. THE MAIN FUNCTION

def run_ai_code_review(repo_url: str, pr_number: int) -> dict:
    """
    The main entry point for running the AI code review agent.
    """
    
    if not os.environ.get("GROQ_API_KEY"):
        log.error("--- AGENT: CRITICAL FAILURE: GROQ_API_KEY not set. ---") 
        return {"status": "error", "message": "GROQ_API_KEY environment variable not set."}
    
    inputs = {
        "repo_url": repo_url,
        "pr_number": pr_number
    }
    
    try:
        final_state = agent_app.invoke(inputs)
        
        if final_state.get("error_message"):
            return final_state["analysis_result"]
        else:
            return {
                "status": "completed",
                "analysis": final_state["analysis_result"]
            }
            
    except Exception as e:
        log.critical(f"--- AGENT: UNHANDLED CRITICAL FAILURE: {e} ---")
        return {"status": "error", "message": f"An unhandled agent error occurred: {e}"}