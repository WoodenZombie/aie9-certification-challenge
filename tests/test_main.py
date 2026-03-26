from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app


def test_route_agent_fresh_request_starts_gatekeeper_flow() -> None:
    """Ensure routing starts with gatekeeper for a fresh request.

    Args:
        None: Uses mocked graph invocation.

    Returns:
        None: Asserts on response and invocation payload.
    """

    mock_invoke = MagicMock(return_value={"action": "awaiting_user_answer"})

    with patch("app.main.learning_graph.invoke", mock_invoke):
        client = TestClient(app)
        response = client.post(
            "/agent/route", json={"user_id": "user-1", "target_topic_id": "topic-1"}
        )

    assert response.status_code == 200
    assert response.json() == {"action": "awaiting_user_answer"}
    mock_invoke.assert_called_once_with(
        {
            "user_id": "user-1",
            "target_topic_id": "topic-1",
            "messages": [],
            "action": None,
        }
    )


def test_route_agent_reply_triggers_evaluator_flow() -> None:
    """Ensure routing processes replies with evaluator inputs.

    Args:
        None: Uses mocked graph invocation.

    Returns:
        None: Asserts on response and invocation payload.
    """

    mock_invoke = MagicMock(return_value={"action": "passed"})

    payload = {
        "user_id": "user-1",
        "target_topic_id": "topic-1",
        "user_message": "My answer",
        "assessing_topic_id": "topic-1",
    }

    with patch("app.main.learning_graph.invoke", mock_invoke):
        client = TestClient(app)
        response = client.post("/agent/route", json=payload)

    assert response.status_code == 200
    assert response.json() == {"action": "passed"}
    mock_invoke.assert_called_once_with(
        {
            "user_id": "user-1",
            "target_topic_id": "topic-1",
            "user_message": "My answer",
            "assessing_topic_id": "topic-1",
            "messages": [],
            "action": None,
        }
    )
