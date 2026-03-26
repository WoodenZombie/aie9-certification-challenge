from unittest.mock import MagicMock, patch

import pytest

from app.agents import (
    EvaluationResult,
    assessor_node,
    evaluator_node,
    gatekeeper_node,
    route_initial_step,
)
from app.database import AccessResult


def test_gatekeeper_node_pass_routes_to_target_topic() -> None:
    """Ensure gatekeeper routes to target topic when prerequisites pass.

    Args:
        None: Uses mocked database response.

    Returns:
        None: Asserts on state output.
    """

    state = {"user_id": "user-1", "target_topic_id": "topic-1"}
    access_result = AccessResult(
        status="Pass",
        user_id="user-1",
        target_topic_id="topic-1",
        message="ok",
    )
    mock_db = MagicMock()
    mock_db.check_access.return_value = access_result

    with patch("app.agents.get_db_client", return_value=mock_db):
        result = gatekeeper_node(state)

    assert result["assessing_topic_id"] == "topic-1"
    assert result["action"] == "ready_to_assess"


def test_gatekeeper_node_fail_routes_to_weakest_prereq() -> None:
    """Ensure gatekeeper routes to weakest prerequisite when failing.

    Args:
        None: Uses mocked database response.

    Returns:
        None: Asserts on state output.
    """

    state = {"user_id": "user-1", "target_topic_id": "topic-1"}
    access_result = AccessResult(
        status="Fail",
        user_id="user-1",
        target_topic_id="topic-1",
        weakest_prerequisite_topic_id="topic-0",
        weakest_prerequisite_topic_name="Intro",
        message="nope",
    )
    mock_db = MagicMock()
    mock_db.check_access.return_value = access_result

    with patch("app.agents.get_db_client", return_value=mock_db):
        result = gatekeeper_node(state)

    assert result["assessing_topic_id"] == "topic-0"
    assert result["action"] == "ready_to_assess"


def test_assessor_node_generates_question_and_updates_action() -> None:
    """Validate assessor emits a question and awaiting action.

    Args:
        None: Uses mocked OpenAI response.

    Returns:
        None: Asserts on state output.
    """

    state = {"assessing_topic_id": "topic-1", "messages": ["prev"]}

    response = MagicMock()
    response.choices = [MagicMock(message=MagicMock(content="What is topic-1?"))]

    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = response

    mock_db = MagicMock()
    mock_db.get_full_topic_content.return_value = "fact one\nfact two"

    with patch("app.agents.get_db_client", return_value=mock_db), patch(
        "app.agents.openai_client", mock_client
    ):
        result = assessor_node(state)

    assert result["action"] == "awaiting_user_answer"
    assert result["messages"][-1] == "What is topic-1?"


def test_evaluator_node_pass_updates_mastery_and_routes() -> None:
    """Validate evaluator routes on passing score and updates mastery.

    Args:
        None: Uses mocked OpenAI evaluation.

    Returns:
        None: Asserts on state output and DB updates.
    """

    state = {
        "user_id": "user-1",
        "assessing_topic_id": "topic-1",
        "user_message": "my answer",
        "messages": [],
    }
    retrieval = {"chunks": [{"content": "ground truth"}]}
    evaluation = EvaluationResult(score=0.9, feedback="Nice work")

    completion = MagicMock()
    completion.choices = [MagicMock(message=MagicMock(parsed=evaluation))]

    mock_client = MagicMock()
    mock_client.beta.chat.completions.parse.return_value = completion

    mock_db = MagicMock()

    with patch("app.agents.get_filtered_context", return_value=retrieval), patch(
        "app.agents.openai_client", mock_client
    ), patch("app.agents.get_db_client", return_value=mock_db):
        result = evaluator_node(state)

    mock_db.update_user_mastery.assert_called_once_with(
        "user-1",
        "topic-1",
        pytest.approx(0.16),
    )
    assert result["action"] == "passed_awaiting_next"
    assert "Grading result" in result["messages"][0]


def test_evaluator_node_fail_updates_mastery_and_routes() -> None:
    """Validate evaluator routes to tutor on failing score.

    Args:
        None: Uses mocked OpenAI evaluation.

    Returns:
        None: Asserts on state output and DB updates.
    """

    state = {
        "user_id": "user-1",
        "assessing_topic_id": "topic-1",
        "user_message": "my answer",
        "messages": [],
    }
    retrieval = {"chunks": [{"content": "ground truth"}]}
    evaluation = EvaluationResult(score=0.5, feedback="Needs review")

    completion = MagicMock()
    completion.choices = [MagicMock(message=MagicMock(parsed=evaluation))]

    mock_client = MagicMock()
    mock_client.beta.chat.completions.parse.return_value = completion

    mock_db = MagicMock()

    with patch("app.agents.get_filtered_context", return_value=retrieval), patch(
        "app.agents.openai_client", mock_client
    ), patch("app.agents.get_db_client", return_value=mock_db):
        result = evaluator_node(state)

    mock_db.update_user_mastery.assert_called_once_with("user-1", "topic-1", 0.0)
    assert result["action"] == "failed_needs_tutor"
    assert "Grading result" in result["messages"][0]


def test_route_initial_step_routes_to_evaluator_when_answer_present() -> None:
    """Ensure evaluator is chosen when awaiting an answer.

    Args:
        None: Uses a prepared state.

    Returns:
        None: Asserts on routing output.
    """

    state = {
        "user_message": "answer",
        "assessing_topic_id": "topic-1",
        "action": "awaiting_user_answer",
    }
    assert route_initial_step(state) == "evaluator"


def test_route_initial_step_routes_to_gatekeeper_when_no_answer() -> None:
    """Ensure gatekeeper is chosen when no action is set.

    Args:
        None: Uses a minimal state.

    Returns:
        None: Asserts on routing output.
    """

    state = {"user_id": "user-1", "target_topic_id": "topic-1"}
    assert route_initial_step(state) == "gatekeeper"
