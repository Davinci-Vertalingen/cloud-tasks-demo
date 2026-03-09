"""Firestore service for task persistence."""

import logging
from functools import lru_cache

import firebase_admin
from firebase_admin import credentials
from google.cloud import firestore

from src.config import get_settings

logger = logging.getLogger(__name__)

COLLECTION = "tasks"


class FirestoreService:
    """Firestore client for storing and retrieving tasks."""

    def __init__(self) -> None:
        settings = get_settings()
        self.project_id = settings.google_cloud_project

        # Initialize Firebase Admin SDK if not already initialized
        try:
            firebase_admin.get_app()
        except ValueError:
            cred = credentials.ApplicationDefault()
            firebase_admin.initialize_app(cred)
            logger.info("Firebase Admin SDK initialized")

        self.db = firestore.Client(project=self.project_id)
        logger.info("Connected to Firestore", extra={"project_id": self.project_id})

    def save_task(self, task_id: str, data: dict) -> None:
        self.db.collection(COLLECTION).document(task_id).set(data)

    def update_task(self, task_id: str, data: dict) -> None:
        self.db.collection(COLLECTION).document(task_id).update(data)

    def get_task(self, task_id: str) -> dict | None:
        doc = self.db.collection(COLLECTION).document(task_id).get()
        return doc.to_dict() if doc.exists else None

    def get_all_tasks(self) -> list[dict]:
        docs = (
            self.db.collection(COLLECTION)
            .order_by("created_at", direction=firestore.Query.DESCENDING)
            .stream()
        )
        return [doc.to_dict() for doc in docs]

    def delete_all_tasks(self) -> None:
        docs = self.db.collection(COLLECTION).stream()
        for doc in docs:
            doc.reference.delete()


@lru_cache
def get_firestore_service() -> FirestoreService:
    """Get FirestoreService singleton instance."""
    return FirestoreService()
