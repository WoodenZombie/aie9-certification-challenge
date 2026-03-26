from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Dict, List, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .agents import build_learning_graph
from .database import get_db_client


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage application lifespan and database connections.

    Args:
        app (FastAPI): FastAPI application instance.

    Returns:
        AsyncIterator[None]: Async generator used by FastAPI for lifespan.
    """

    db = get_db_client()
    yield
    db.close()


app = FastAPI(title="Knowledge Graph Learner API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "https://aie9-certification-challenge.vercel.app"
    ], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

learning_graph = build_learning_graph()


class AccessRequest(BaseModel):
    """Input payload for access and routing endpoints.

    Args:
        user_id (str): Unique identifier for the learner.
        target_topic_id (str): Topic requested by the learner.
        user_message (Optional[str]): Latest user message.
        assessing_topic_id (Optional[str]): Topic currently being assessed.
        current_question (Optional[str]): Current assessment question.
        evaluation_feedback (Optional[str]): Feedback from evaluator node.
        messages (List[str]): Conversation history for the agent.
        current_action (Optional[str]): Action to resume from.

    Returns:
        None: Pydantic model instance for access requests.
    """

    user_id: str
    target_topic_id: str
    user_message: Optional[str] = None
    assessing_topic_id: Optional[str] = None
    current_question: Optional[str] = None
    evaluation_feedback: Optional[str] = None
    messages: List[str] = Field(default_factory=list)
    current_action: Optional[str] = None


class TopicNode(BaseModel):
    """Graph node model returned by the knowledge graph endpoint.

    Args:
        id (str): Topic identifier.
        name (str): Topic name.
        type (str): Topic type (Chapter/Section/etc.).
        parent_id (Optional[str]): Parent topic identifier.
        mastery_score (float): Current mastery score.

    Returns:
        None: Pydantic model instance representing a graph node.
    """

    id: str
    name: str
    type: str
    parent_id: Optional[str] = None
    mastery_score: float


class PrerequisiteEdge(BaseModel):
    """Graph edge model representing prerequisite relationships.

    Args:
        source (str): Source topic identifier.
        target (str): Target topic identifier.

    Returns:
        None: Pydantic model instance representing a graph edge.
    """

    source: str
    target: str


class GraphResponse(BaseModel):
    """Response schema for the graph endpoint.

    Args:
        nodes (List[TopicNode]): List of topic nodes.
        edges (List[PrerequisiteEdge]): List of prerequisite edges.

    Returns:
        None: Pydantic model instance representing graph response.
    """

    nodes: List[TopicNode]
    edges: List[PrerequisiteEdge]


class StrictFairResponse(BaseModel):
    """Response schema for access checks.

    Args:
        status (str): Access status (Pass/Fail).
        message (str): Human readable message.
        missing_prerequisites (List[Dict[str, Any]]): Missing prerequisites.
        redirect_topic_id (Optional[str]): Topic to redirect to if missing.
        agent_messages (List[str]): Messages for the client to display.

    Returns:
        None: Pydantic model instance representing access response.
    """

    status: str
    message: str
    missing_prerequisites: List[Dict[str, Any]] = Field(default_factory=list)
    redirect_topic_id: Optional[str] = None
    agent_messages: List[str] = Field(default_factory=list)


@app.get("/health")
def health() -> Dict[str, str]:
    """Report service health status.

    Args:
        None: This endpoint does not accept arguments.

    Returns:
        Dict[str, str]: Status payload confirming availability.
    """

    return {"status": "ok"}


@app.post("/access/check", response_model=StrictFairResponse)
def check_access_endpoint(payload: AccessRequest) -> StrictFairResponse:
    """Evaluate access based on prerequisite mastery.

    Args:
        payload (AccessRequest): Access request payload.

    Returns:
        StrictFairResponse: Response detailing access status and guidance.
    """

    db = get_db_client()
    result = db.check_access(
        user_id=payload.user_id,
        target_topic_id=payload.target_topic_id,
    )

    if result.status == "Fail":
        return StrictFairResponse(
            status="Fail",
            message=result.message,
            missing_prerequisites=[m.model_dump() for m in result.missing_prerequisites],
            redirect_topic_id=result.weakest_prerequisite_topic_id,
            agent_messages=[
                (
                    "Strict but Fair Policy: Access denied until all prerequisite "
                    "mastery scores exceed 0.8."
                )
            ],
        )

    return StrictFairResponse(status="Pass", message=result.message)


@app.post("/agent/route", response_model=Dict[str, Any])
def route_agent(payload: AccessRequest) -> Dict[str, Any]:
    """Route requests through the LangGraph learning workflow.

    Args:
        payload (AccessRequest): Request containing state inputs.

    Returns:
        Dict[str, Any]: Final state returned by the learning graph.
    """

    initial_state: Dict[str, Any] = {
        "user_id": payload.user_id,
        "target_topic_id": payload.target_topic_id,
        "messages": payload.messages,
        "action": payload.current_action,
    }

    if payload.user_message:
        initial_state["user_message"] = payload.user_message
    if payload.assessing_topic_id:
        initial_state["assessing_topic_id"] = payload.assessing_topic_id
    if payload.current_question:
        initial_state["current_question"] = payload.current_question
    if payload.evaluation_feedback:
        initial_state["evaluation_feedback"] = payload.evaluation_feedback

    return learning_graph.invoke(initial_state)


@app.get("/graph", response_model=GraphResponse)
def get_graph(user_id: str = "user_001") -> GraphResponse:
    """Fetch the knowledge graph enriched with mastery scores.

    Args:
        user_id (str): User identifier for mastery lookup.

    Returns:
        GraphResponse: Graph nodes and edges for the client visualization.
    """

    db = get_db_client()
    nodes, edges = db.get_knowledge_graph(user_id=user_id)
    return GraphResponse(nodes=nodes, edges=edges)