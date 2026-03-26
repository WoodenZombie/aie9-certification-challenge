from unittest.mock import MagicMock, patch

from app.database import Neo4jClient


def _build_client_with_rows(
    prereq_rows: list[dict],
    mastery_rows: list[dict],
) -> tuple[Neo4jClient, MagicMock]:
    """Create a Neo4j client with mocked query results.

    Args:
        prereq_rows (list[dict]): Rows returned for prerequisites.
        mastery_rows (list[dict]): Rows returned for mastery scores.

    Returns:
        tuple[Neo4jClient, MagicMock]: Client and session mock.
    """

    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__.return_value = mock_session
    mock_driver.session.return_value.__exit__.return_value = None
    mock_session.run.side_effect = [
        prereq_rows,
        [{"topic_id": "topic-1", "score": 0.0, "attempts": 0}],
        mastery_rows,
    ]

    with patch("app.database.GraphDatabase.driver", return_value=mock_driver), patch(
        "app.database.OpenAI"
    ):
        client = Neo4jClient()

    return client, mock_session


def test_check_access_pass_when_all_mastery_above_threshold() -> None:
    """Ensure access passes when all prerequisites exceed threshold.

    Args:
        None: Uses mocked database rows.

    Returns:
        None: Asserts on access status.
    """

    prereq_rows = [{"topic_id": "pre-1", "topic_name": "Intro"}]
    mastery_rows = [{"topic_id": "pre-1", "score": 0.9, "attempts": 2}]

    client, _ = _build_client_with_rows(prereq_rows, mastery_rows)

    result = client.check_access(user_id="user-1", target_topic_id="topic-1")

    assert result.status == "Pass"
    assert result.missing_prerequisites == []


def test_check_access_fail_identifies_weakest_link() -> None:
    """Ensure access fails and returns the weakest prerequisite.

    Args:
        None: Uses mocked database rows.

    Returns:
        None: Asserts on weakest prerequisite identifiers.
    """

    prereq_rows = [
        {"topic_id": "pre-1", "topic_name": "Intro"},
        {"topic_id": "pre-2", "topic_name": "Basics"},
    ]
    mastery_rows = [
        {"topic_id": "pre-1", "score": 0.5, "attempts": 1},
        {"topic_id": "pre-2", "score": 0.95, "attempts": 3},
    ]

    client, _ = _build_client_with_rows(prereq_rows, mastery_rows)

    result = client.check_access(user_id="user-1", target_topic_id="topic-1")

    assert result.status == "Fail"
    assert result.weakest_prerequisite_topic_id == "pre-1"
    assert len(result.missing_prerequisites) == 1


def test_update_user_mastery_executes_query_with_params() -> None:
    """Ensure update query receives the expected parameters.

    Args:
        None: Uses mocked Neo4j driver.

    Returns:
        None: Asserts on session run call arguments.
    """

    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__.return_value = mock_session
    mock_driver.session.return_value.__exit__.return_value = None

    with patch("app.database.GraphDatabase.driver", return_value=mock_driver), patch(
        "app.database.OpenAI"
    ):
        client = Neo4jClient()

    client.update_user_mastery(user_id="user-1", topic_id="topic-1", delta=0.95)

    mock_session.run.assert_called_once()
    _, kwargs = mock_session.run.call_args
    assert kwargs["user_id"] == "user-1"
    assert kwargs["topic_id"] == "topic-1"
    assert kwargs["delta"] == 0.95
