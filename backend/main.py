from fastapi import FastAPI

app = FastAPI(
    title="EvalAI API",
    description="Backend API for EvalAI - AI-Powered Academic Assessment Platform",
    version="1.0.0"
)


@app.get("/")
def home():
    return {
        "message": "EvalAI API is running",
        "status": "success"
    }