# Cloud Tasks Demo

Demo application showing how Google Cloud Tasks works. Create tasks via Swagger UI, watch them appear in a list, and Cloud Tasks processes them one by one.

## The Problem

100 users each submit 10 documents for translation — that's 1,000 tasks hitting your API at once. Without a queue, your service would try to process all 1,000 simultaneously, likely crashing or timing out.

```mermaid
graph LR
    U1["👤 User 1<br/>10 documents"] -->|POST /tasks| API["FastAPI"]
    U2["👤 User 2<br/>10 documents"] -->|POST /tasks| API
    U3["👤 ...<br/>10 documents"] -->|POST /tasks| API
    U100["👤 User 100<br/>10 documents"] -->|POST /tasks| API
    API -->|"1,000 tasks"| Queue["Cloud Tasks Queue<br/>max concurrent: 1"]
    Queue -->|"One at a time"| Process["POST /tasks/{id}/process"]
```

## The Solution: Cloud Tasks Queue

Cloud Tasks acts as a buffer. All 1,000 tasks are accepted instantly (QUEUED), but the queue dispatches them one by one to the processing endpoint.

```mermaid
sequenceDiagram
    actor U1 as User 1
    actor U2 as User 2
    participant API as FastAPI
    participant Store as Firestore
    participant Queue as Cloud Tasks Queue

    U1->>API: POST /tasks (doc 1/10)
    API->>Store: Save (QUEUED)
    API->>Queue: Enqueue
    API-->>U1: 200 OK (QUEUED)

    U2->>API: POST /tasks (doc 1/10)
    API->>Store: Save (QUEUED)
    API->>Queue: Enqueue
    API-->>U2: 200 OK (QUEUED)

    Note over U1,U2: All 1,000 tasks accepted<br/>in seconds

    Note over Queue: Queue dispatches one at a time

    Queue->>API: POST /tasks/{id}/process (doc 1)
    API->>Store: QUEUED → PROCESSING
    Note over API: Translate document (~5s)
    API->>Store: PROCESSING → COMPLETED
    API-->>Queue: 200 OK

    Queue->>API: POST /tasks/{id}/process (doc 2)
    API->>Store: QUEUED → PROCESSING
    Note over API: Translate document (~5s)
    API->>Store: PROCESSING → COMPLETED
    API-->>Queue: 200 OK

    Note over Queue: ...continues for all 1,000 tasks
```

## Task Lifecycle

Each of the 1,000 tasks goes through the same lifecycle:

```mermaid
stateDiagram-v2
    [*] --> QUEUED: User submits document
    QUEUED --> PROCESSING: Cloud Tasks picks it up
    PROCESSING --> COMPLETED: Translation done
    PROCESSING --> FAILED: On error
    COMPLETED --> [*]
    FAILED --> [*]
```

## Error Handling

Cloud Tasks automatically retries based on the HTTP response from Cloud Run:

| HTTP Response | Cloud Tasks Action | Example |
|---|---|---|
| `200` OK | Task removed from queue (done) | Translation completed successfully |
| `201` Created | Task removed from queue (done) | — |
| `204` No Content | Task removed from queue (done) | — |
| `400` Bad Request | **No retry** — task removed | Invalid task ID, malformed payload |
| `401` Unauthorized | **No retry** — task removed | OIDC token rejected |
| `403` Forbidden | **No retry** — task removed | Service account lacks permissions |
| `404` Not Found | **No retry** — task removed | Task deleted before processing |
| `409` Conflict | **No retry** — task removed | Task already processed |
| `429` Too Many Requests | **Retry** with backoff | Cloud Run rate limiting |
| `500` Internal Server Error | **Retry** with backoff | Unhandled exception in code |
| `502` Bad Gateway | **Retry** with backoff | Cloud Run instance crashed |
| `503` Service Unavailable | **Retry** with backoff | Cloud Run scaling up (cold start) |
| `504` Gateway Timeout | **Retry** with backoff | Processing exceeded request timeout |
| Connection refused | **Retry** with backoff | Cloud Run instance not ready |

**Rule of thumb:** 2xx/4xx = task is done (success or permanent failure). 5xx/network errors = Cloud Tasks retries automatically.

```mermaid
sequenceDiagram
    participant Queue as Cloud Tasks Queue
    participant API as Cloud Run

    Queue->>API: POST /tasks/{id}/process
    API-->>Queue: 500 Internal Server Error

    Note over Queue: Wait (exponential backoff)

    Queue->>API: POST /tasks/{id}/process (retry 1)
    API-->>Queue: 503 Service Unavailable

    Note over Queue: Wait longer

    Queue->>API: POST /tasks/{id}/process (retry 2)
    API-->>Queue: 200 OK

    Note over Queue: Task completed, removed from queue
```

## Queue Over Time

With `max-concurrent-dispatches=1` and each task taking ~5 seconds, the queue drains gradually while the API stays responsive:

```mermaid
graph TB
    subgraph "t=0s — All users submit"
        A["1,000 tasks QUEUED<br/>0 PROCESSING<br/>0 COMPLETED"]
    end
    subgraph "t=5s"
        B["999 QUEUED<br/>1 PROCESSING<br/>0 COMPLETED"]
    end
    subgraph "t=30s"
        C["994 QUEUED<br/>1 PROCESSING<br/>5 COMPLETED"]
    end
    subgraph "t=5000s (~83 min)"
        D["0 QUEUED<br/>0 PROCESSING<br/>1,000 COMPLETED"]
    end
    A --> B --> C --> D
```

## Deployment

```mermaid
graph LR
    subgraph "Google Cloud — europe-west1"
        CR["Cloud Run<br/>cloud-tasks-demo"]
        CTQ["Cloud Tasks<br/>demo-queue<br/>max concurrent: 1"]
        FS["Firestore<br/>tasks collection"]
    end

    CR -->|"save/update status"| FS
    CTQ -->|"POST /tasks/{id}/process<br/>OIDC auth"| CR
    CR -->|"create_task()"| CTQ
```

## Quickstart

```bash
./deploy.sh
# Swagger UI: https://cloud-tasks-demo-qjgjz5nxoa-ew.a.run.app/docs
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/tasks` | Create a new task |
| `GET` | `/tasks` | List all tasks |
| `POST` | `/tasks/{id}/process` | Callback endpoint (Cloud Tasks) |
| `DELETE` | `/tasks` | Reset all tasks |
| `GET` | `/health` | Health check |

## Project Structure

```
├── src/
│   ├── config.py          # Pydantic Settings configuration
│   ├── models.py          # Data models (TaskItem, TaskStatus)
│   ├── main.py            # FastAPI app with all endpoints
│   ├── cloud_tasks.py     # Cloud Tasks service (singleton)
│   └── firestore.py       # Firestore service for task persistence
├── deploy.sh              # One-click deploy script
├── Dockerfile             # Cloud Run container
├── pyproject.toml         # UV project definition
└── .env.example           # Example configuration
```
