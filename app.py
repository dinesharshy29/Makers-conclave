import json
from typing import Dict, Any, Optional

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from my_env.env import InsiderThreatEnv
from my_env.tasks import TASK_REGISTRY

app = FastAPI(title="ShadowSOC Web UI")

# Global env instance (single-user demo limit)
env = InsiderThreatEnv()

class ActionRequest(BaseModel):
    action_type: str
    parameters: dict

@app.get("/api/tasks")
def get_tasks():
    return [
        {
            "id": k, 
            "title": v.title, 
            "difficulty": v.difficulty.value,
            "description": v.description
        } 
        for k, v in TASK_REGISTRY.items()
    ]

@app.post("/api/reset/{task_id}")
def reset(task_id: str):
    if task_id not in TASK_REGISTRY:
        raise HTTPException(status_code=404, detail="Task not found")
    obs = env.reset(task_id)
    return {"observation": obs, "state": env.state()}

@app.post("/api/step")
def step(action: ActionRequest):
    try:
        # Pass dict action to step
        obs, reward, done, info = env.step(action.model_dump())
        return {
            "observation": obs,
            "reward": reward,
            "done": done,
            "info": info,
            "state": env.state()
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/state")
def get_state():
    return env.state()

# Mount static files to serve standard Web UI
app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    print("Running ShadowSOC UI on http://127.0.0.1:8000")
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
