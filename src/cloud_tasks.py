"""Google Cloud Tasks service for creating demo tasks."""

import json
import logging
from typing import Any

from google.cloud import tasks_v2

from src.config import get_settings

logger = logging.getLogger(__name__)


class CloudTasksService:
    """Service for creating Cloud Tasks that callback to the process endpoint."""

    def __init__(self) -> None:
        self.client = tasks_v2.CloudTasksClient()
        settings = get_settings()

        self.project_id = settings.google_cloud_project
        self.location = settings.google_cloud_tasks_location
        self.queue_name = settings.queue_name
        self.queue_path = self.client.queue_path(
            self.project_id, self.location, self.queue_name
        )

        logger.info(
            "CloudTasksService initialized",
            extra={"queue_path": self.queue_path},
        )

    def create_process_task(self, task_id: str) -> str:
        """Create a Cloud Task that POSTs to /tasks/{task_id}/process.

        Returns the Cloud Task name (full resource path).
        """
        settings = get_settings()
        url = f"{settings.service_url}/tasks/{task_id}/process"

        http_request: dict[str, Any] = {
            "http_method": tasks_v2.HttpMethod.POST,
            "url": url,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"task_id": task_id}).encode(),
        }

        # Add OIDC token for HTTPS URLs (required for Cloud Run)
        if url.startswith("https://") and settings.service_account_email:
            http_request["oidc_token"] = {
                "service_account_email": settings.service_account_email,
            }

        task = {"http_request": http_request}

        response = self.client.create_task(
            request={"parent": self.queue_path, "task": task}
        )

        logger.info(
            "Cloud Task created",
            extra={"task_id": task_id, "task_name": response.name},
        )

        return str(response.name)


# Singleton
_cloud_tasks_service: CloudTasksService | None = None


def get_cloud_tasks_service() -> CloudTasksService:
    """Get CloudTasksService singleton instance."""
    global _cloud_tasks_service
    if _cloud_tasks_service is None:
        _cloud_tasks_service = CloudTasksService()
    return _cloud_tasks_service
