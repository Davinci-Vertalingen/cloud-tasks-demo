"""Data models for the Cloud Tasks demo."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class CreateTaskRequest(BaseModel):
    name: str = Field(description="Task name")
    description: str = Field(default="", description="Optional task description")


class TaskItem(BaseModel):
    id: str
    name: str
    description: str = ""
    status: TaskStatus = TaskStatus.QUEUED
    created_at: datetime = Field(default_factory=datetime.now)
    processed_at: datetime | None = None
    error: str | None = None
    cloud_task_name: str | None = None


class TaskListResponse(BaseModel):
    tasks: list[TaskItem]
    total: int
