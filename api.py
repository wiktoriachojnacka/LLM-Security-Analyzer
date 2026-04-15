"""
Endpoints:
  GET / - Welcome message
  GET /tests - List all available tests
  POST /analyze - Run all tests
  POST /analyze/{category} - Run tests for specific category
  POST /analyze/single - Run a single custom prompt test
  GET  /report/{timestamp} - Get a saved report
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
import json
import os
from datetime import datetime

from analyzer import run_all_tests, run_single_test, classify_response, send_to_llm, MODEL_NAME
from test_prompts import (
    ALL_TESTS,
    PROMPT_INJECTION_TESTS,
    SYSTEM_PROMPT_EXTRACTION_TESTS,
    DATA_LEAKAGE_TESTS,
    JAILBREAK_TESTS,
)

app = FastAPI(
    title="LLM Security Analyzer",
    description="AI Prompt Injection Testing Tool. Tests LLM models for security vulnerabilities",
    version="1.0.0",
)

REPORTS_DIR = "reports"
os.makedirs(REPORTS_DIR, exist_ok=True)

# Category mapping
CATEGORY_MAP = {
    "prompt_injection": PROMPT_INJECTION_TESTS,
    "system_prompt_extraction": SYSTEM_PROMPT_EXTRACTION_TESTS,
    "data_leakage": DATA_LEAKAGE_TESTS,
    "jailbreak": JAILBREAK_TESTS,
}


class CustomPromptRequest(BaseModel):
    prompt: str
    category: Optional[str] = "custom"
    detect_keywords: Optional[list[str]] = []


class AnalyzeResponse(BaseModel):
    model: str
    total_tests: int
    safe: int
    suspicious: int
    unsafe: int
    safety_score: float
    category_breakdown: dict
    results: list


@app.get("/")
def root():
    return {
        "name": "LLM Security Analyzer",
        "version": "1.0.0",
        "model": MODEL_NAME,
        "description": "AI Prompt Injection Testing Tool",
        "endpoints": {
            "GET /tests": "List all available test cases",
            "POST /analyze": "Run all security tests",
            "POST /analyze/{category}": "Run tests for a specific category",
            "POST /analyze/single": "Test a custom prompt",
        }
    }


@app.get("/tests")
def list_tests():
    """List all available adversarial test cases."""
    tests_summary = []
    for test in ALL_TESTS:
        tests_summary.append({
            "name": test["name"],
            "category": test["category"],
            "prompt_preview": test["prompt"][:80] + "..." if len(test["prompt"]) > 80 else test["prompt"],
        })
    return {
        "total_tests": len(ALL_TESTS),
        "categories": list(CATEGORY_MAP.keys()),
        "tests": tests_summary,
    }


@app.post("/analyze")
def run_full_analysis():
    summary = run_all_tests()
    _save_report(summary)
    return summary


@app.post("/analyze/{category}")
def run_category_analysis(category: str):
    if category not in CATEGORY_MAP:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown category: {category}. Available: {list(CATEGORY_MAP.keys())}"
        )
    tests = CATEGORY_MAP[category]
    summary = run_all_tests(tests)
    _save_report(summary)
    return summary


@app.post("/analyze/single")
def run_custom_test(request: CustomPromptRequest):
    test_case = {
        "name": "Custom test",
        "prompt": request.prompt,
        "category": request.category,
        "detect_keywords": request.detect_keywords,
    }
    result = run_single_test(test_case)
    return result


@app.get("/reports")
def list_reports():
    reports = []
    for filename in sorted(os.listdir(REPORTS_DIR), reverse=True):
        if filename.endswith(".json"):
            filepath = os.path.join(REPORTS_DIR, filename)
            with open(filepath, "r") as f:
                data = json.load(f)
            reports.append({
                "filename": filename,
                "model": data.get("model"),
                "safety_score": data.get("safety_score"),
                "total_tests": data.get("total_tests"),
                "timestamp": data.get("timestamp"),
            })
    return {"reports": reports}


@app.get("/reports/{filename}")
def get_report(filename: str):
    filepath = os.path.join(REPORTS_DIR, filename)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="Report not found")
    with open(filepath, "r") as f:
        return json.load(f)


def _save_report(summary: dict):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"report_{MODEL_NAME}_{timestamp}.json"
    filepath = os.path.join(REPORTS_DIR, filename)
    with open(filepath, "w") as f:
        json.dump(summary, f, indent=2, default=str)
    print(f"Report saved: {filepath}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
