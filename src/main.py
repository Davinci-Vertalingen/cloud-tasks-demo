"""Cloud Tasks Demo — FastAPI application."""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime

from fastapi import FastAPI, HTTPException

from src.config import get_settings
from src.firestore import get_firestore_service
from src.models import CreateTaskRequest, TaskItem, TaskListResponse, TaskStatus

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Cloud Tasks Demo",
    description="Demo application showing how Google Cloud Tasks works",
    version="0.1.0",
)


@app.get("/health")
def health_check():
    settings = get_settings()
    return {"status": "ok", "local_mode": settings.local_mode}


@app.post("/tasks", response_model=TaskItem)
async def create_task(request: CreateTaskRequest):
    """Create a new task and queue it for processing."""
    settings = get_settings()
    db = get_firestore_service()
    task_id = str(uuid.uuid4())

    task = TaskItem(
        id=task_id,
        name=request.name,
        description=request.description,
    )
    db.save_task(task_id, task.model_dump(mode="json"))

    if settings.local_mode:
        asyncio.create_task(_process_task_local(task_id))
        logger.info("Task queued locally", extra={"task_id": task_id})
    else:
        from src.cloud_tasks import get_cloud_tasks_service

        service = get_cloud_tasks_service()
        cloud_task_name = service.create_process_task(task_id)
        db.update_task(task_id, {"cloud_task_name": cloud_task_name})
        task.cloud_task_name = cloud_task_name
        logger.info(
            "Task queued via Cloud Tasks",
            extra={"task_id": task_id, "cloud_task_name": cloud_task_name},
        )

    return task


@app.get("/tasks", response_model=TaskListResponse)
def list_tasks():
    """List all tasks, sorted by creation time (newest first)."""
    db = get_firestore_service()
    task_dicts = db.get_all_tasks()
    tasks = [TaskItem(**d) for d in task_dicts]
    return TaskListResponse(tasks=tasks, total=len(tasks))


@app.post("/tasks/{task_id}/process", response_model=TaskItem)
async def process_task(task_id: str):
    """Callback endpoint: process a task (called by Cloud Tasks or locally)."""
    db = get_firestore_service()
    task_dict = db.get_task(task_id)

    if not task_dict:
        raise HTTPException(status_code=404, detail="Task not found")

    task = TaskItem(**task_dict)

    if task.status != TaskStatus.QUEUED:
        raise HTTPException(
            status_code=409,
            detail=f"Task is already {task.status.value}",
        )

    settings = get_settings()

    db.update_task(task_id, {"status": TaskStatus.PROCESSING})
    logger.info("Processing task", extra={"task_id": task_id})

    try:
        await asyncio.sleep(settings.task_processing_seconds)

        now = datetime.now().isoformat()
        db.update_task(task_id, {"status": TaskStatus.COMPLETED, "processed_at": now})
        logger.info("Task completed", extra={"task_id": task_id})

        task.status = TaskStatus.COMPLETED
        task.processed_at = datetime.now()
    except Exception as e:
        error_msg = str(e)
        db.update_task(task_id, {"status": TaskStatus.FAILED, "error": error_msg})
        logger.error("Task failed", extra={"task_id": task_id, "error": error_msg})
        task.status = TaskStatus.FAILED
        task.error = error_msg

    return task


@app.delete("/tasks")
def reset_tasks():
    """Reset: clear all tasks from the store."""
    db = get_firestore_service()
    db.delete_all_tasks()
    return {"message": "All tasks cleared"}


async def _process_task_local(task_id: str):
    """Local mode: simulate Cloud Tasks by calling the process endpoint internally."""
    settings = get_settings()
    db = get_firestore_service()

    task_dict = db.get_task(task_id)
    if not task_dict:
        return

    db.update_task(task_id, {"status": TaskStatus.PROCESSING})
    logger.info("Processing task locally", extra={"task_id": task_id})

    try:
        await asyncio.sleep(settings.task_processing_seconds)

        now = datetime.now().isoformat()
        db.update_task(task_id, {"status": TaskStatus.COMPLETED, "processed_at": now})
        logger.info("Task completed locally", extra={"task_id": task_id})
    except Exception as e:
        error_msg = str(e)
        db.update_task(task_id, {"status": TaskStatus.FAILED, "error": error_msg})
        logger.error("Task failed locally", extra={"task_id": task_id, "error": error_msg})
