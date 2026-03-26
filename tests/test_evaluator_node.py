from unittest.mock import MagicMock

from pytest_mock import MockerFixture

from app.agents import EvaluationResult, evaluator_node


def _build_completion(evaluation: EvaluationResult) -> MagicMock:
    """Build a mocked completion object for evaluator tests.

    Args:
        evaluation (EvaluationResult): Evaluation data to return.

    Returns:
        MagicMock: Mocked completion object.
    """

    completion = MagicMock()
    completion.choices = [MagicMock(message=MagicMock(parsed=evaluation))]
    return completion


def test_evaluator_perfect_score(mocker: MockerFixture) -> None:
    """Ensure evaluator routes to next question on perfect score.

    Args:
        mocker (MockerFixture): Pytest mocker fixture.

    Returns:
        None: Asserts on action and mastery updates.
    """

    state = {
        "user_id": "user-1",
        "assessing_topic_id": "topic-1",
        "user_message": "[4, 6]",
        "current_question": "Add [1, 2] and [3, 4]",
        "mastery_score": 0.5,
    }
    evaluation = EvaluationResult(score=1.0, feedback="Perfect.")

    mock_db = mocker.Mock()
    mocker.patch("app.agents.get_db_client", return_value=mock_db)

    mocker.patch(
        "app.agents.get_filtered_context",
        return_value={"chunks": [{"content": "Dummy textbook context."}]},
    )

    completion = _build_completion(evaluation)
    mock_openai = mocker.patch("app.agents.openai_client")
    mock_openai.beta.chat.completions.parse.return_value = completion

    result = evaluator_node(state)

    assert result["action"] == "passed_awaiting_next"
    assert result["mastery_score"] == 0.7
    assert any("100.0%" in message for message in result["messages"])


def test_evaluator_needs_help_bypass(mocker: MockerFixture) -> None:
    """Ensure help requests bypass evaluation and route to tutor.

    Args:
        mocker (MockerFixture): Pytest mocker fixture.

    Returns:
        None: Asserts on action and side effects.
    """

    state = {
        "user_id": "user-1",
        "assessing_topic_id": "topic-1",
        "user_message": "I don't know how to do this",
        "mastery_score": 0.5,
    }

    mock_db = mocker.Mock()
    mocker.patch("app.agents.get_db_client", return_value=mock_db)

    mock_openai = mocker.patch("app.agents.openai_client")

    result = evaluator_node(state)

    mock_openai.beta.chat.completions.parse.assert_not_called()
    assert result["action"] == "failed_needs_tutor"
    assert "USER_REQUESTED_HELP" in result["evaluation_feedback"]
    mock_db.update_user_mastery.assert_called_once_with("user-1", "topic-1", -0.1)


def test_evaluator_failed_score(mocker: MockerFixture) -> None:
    """Ensure evaluator routes to tutor on incorrect answers.

    Args:
        mocker (MockerFixture): Pytest mocker fixture.

    Returns:
        None: Asserts on action and mastery updates.
    """

    state = {
        "user_id": "user-1",
        "assessing_topic_id": "topic-1",
        "user_message": "[0, 0]",
        "current_question": "Add [1, 2] and [3, 4]",
        "mastery_score": 0.5,
    }
    evaluation = EvaluationResult(score=0.0, feedback="Incorrect addition.")

    mock_db = mocker.Mock()
    mocker.patch("app.agents.get_db_client", return_value=mock_db)

    mocker.patch(
        "app.agents.get_filtered_context",
        return_value={"chunks": [{"content": "Dummy textbook context."}]},
    )

    completion = _build_completion(evaluation)
    mock_openai = mocker.patch("app.agents.openai_client")
    mock_openai.beta.chat.completions.parse.return_value = completion

    result = evaluator_node(state)

    assert result["action"] == "failed_needs_tutor"
    assert result["mastery_score"] == 0.3
    assert result["evaluation_feedback"] == "Incorrect addition."
