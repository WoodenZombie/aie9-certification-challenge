from __future__ import annotations

import operator
import os
import random
from typing import Annotated, Any, List, Optional, TypedDict

from langgraph.graph import END, StateGraph
from openai import OpenAI
from pydantic import BaseModel, Field

from .database import get_db_client
from .retrieval import get_filtered_context


openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


class AgentState(TypedDict, total=False):
    """State container for the learning workflow.

    Args:
        total (bool): Whether all keys are required for instances.

    Returns:
        None: This type is used for type checking only.
    """

    user_id: str
    target_topic_id: str
    user_message: Optional[str]
    assessing_topic_id: Optional[str]
    messages: Annotated[List[str], operator.add]
    action: str
    current_question: Optional[str]
    evaluation_feedback: Optional[str]
    mastery_score: float


class EvaluationResult(BaseModel):
    """Structured grading output for user responses.

    Args:
        score (float): Score from 0.0 to 1.0.
        feedback (str): Brief academic feedback on the specific error.

    Returns:
        None: Pydantic model instance representing evaluation results.
    """

    score: float = Field(
        description=(
            "Score from 0.0 to 1.0. 1.0=Perfect, 0.5=Partial, "
            "0.0=Wrong/IDK."
        )
    )
    feedback: str = Field(description="Brief academic feedback on the specific error.")


class TutorResponse(BaseModel):
    """Structured tutor response for the conversation flow.

    Args:
        message (str): Conversational response. Use LaTeX for math.
        issue_new_assessment (bool): Whether to issue a new assessment.

    Returns:
        None: Pydantic model instance representing tutor response.
    """

    message: str = Field(description="Conversational response. Use LaTeX for math.")
    issue_new_assessment: bool = Field(
        description=(
            "True if student understands and is ready for a new test. "
            "False if still teaching."
        )
    )


def gatekeeper_node(state: AgentState) -> AgentState:
    """Resolve the assessment topic based on prerequisite mastery.

    Args:
        state (AgentState): Current workflow state for the user.

    Returns:
        AgentState: Updated state including routing action and topic.
    """

    db = get_db_client()
    result = db.check_access(
        user_id=state["user_id"],
        target_topic_id=state["target_topic_id"],
    )

    if result.status == "Pass":
        return {
            "assessing_topic_id": state["target_topic_id"],
            "action": "ready_to_assess",
            "mastery_score": result.current_mastery,
        }

    msg = (
        "System: Redirecting to "
        f"'{result.weakest_prerequisite_topic_name}'. "
        "You need to master this foundation first."
    )
    return {
        "assessing_topic_id": result.weakest_prerequisite_topic_id,
        "messages": [msg],
        "action": "ready_to_assess",
        "mastery_score": result.current_mastery,
    }


def assessor_node(state: AgentState) -> AgentState:
    """Generate a new assessment question aligned to mastery level.

    Args:
        state (AgentState): Current workflow state for the user.

    Returns:
        AgentState: Updated state including the new question.
    """

    topic = state["assessing_topic_id"]
    current_score = state.get("mastery_score", 0.0)

    if current_score < 0.3:
        difficulty = (
            "Beginner: Focus on basic identification and single-step "
            "calculation."
        )
    elif current_score < 0.7:
        difficulty = (
            "Intermediate: Focus on multi-step application and relating "
            "two concepts."
        )
    else:
        difficulty = (
            "Advanced: Focus on edge cases, complex derivations, or "
            "optimization scenarios."
        )

    question_mode = random.choice(
        [
            "Procedural Calculation: An isomorphic word problem requiring the "
            "student to compute an answer using the formulas provided. Change "
            "the scenario and numbers from the textbook.",
            "Conceptual Understanding: A 'thinking' question that asks the "
            "student to explain *why* a concept works, the geometric intuition "
            "behind it, or what happens to the system if a specific parameter "
            "approaches zero or infinity.",
            "Analytical Application: A scenario where the student must decide "
            "*which* mathematical tool to use from the text and justify their "
            "choice, without necessarily crunching the numbers.",
        ]
    )

    context_text = get_db_client().get_full_topic_content(topic)

    prompt = f"""You are a strict MML Professor. Generate ONE assessment question for the topic: {topic}.

        DIFFICULTY LEVEL: {difficulty} (Current student mastery: {current_score})
        PEDAGOGICAL MODE: {question_mode}

        CONTEXT FROM TEXTBOOK:
        {context_text}

        INSTRUCTIONS:
        - Base the core concepts strictly on the CONTEXT FROM TEXTBOOK.
        - Match complexity to the DIFFICULTY LEVEL provided.
        - CRITICAL: You MUST format your question to strictly follow the assigned PEDAGOGICAL MODE above.
        - If the mode is Conceptual or Analytical, DO NOT ask for a numerical calculation. Test their deep understanding of the text.
        - CRITICAL: DO NOT PROVIDE THE ANSWER, SOLUTION, OR "Answer:" LABEL. OUTPUT ONLY THE QUESTION ITSELF.

        STRICT MATHEMATICAL FORMATTING (If applicable):
        - Wrap ALL inline math with single dollar signs: $v = [2, 3]$
        - Wrap ALL block equations with double dollar signs: $$ \\mathbf{{a}} + \\mathbf{{b}} = \\begin{{bmatrix}} 6 \\ 4 \\end{{bmatrix}} $$
        - ABSOLUTELY NEVER use \\( or \\) for inline math.
        - ABSOLUTELY NEVER use \\[ or \\] for block math.
        """

    response = openai_client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
    )

    question = response.choices[0].message.content

    return {
        "current_question": question,
        "messages": [question],
        "action": "awaiting_user_answer",
    }


def evaluator_node(state: AgentState) -> AgentState:
    """Grade the user's answer and update mastery.

    Args:
        state (AgentState): Current workflow state for the user.

    Returns:
        AgentState: Updated state with grading feedback and routing action.
    """

    topic = state["assessing_topic_id"]
    user_answer = state.get("user_message", "")
    current_question = state.get("current_question", "")
    current_mastery = state.get("mastery_score", 0.0)

    help_keywords = ["don't know", "idk", "explain", "help", "what is", "not sure"]
    if any(keyword in user_answer.lower() for keyword in help_keywords):
        get_db_client().update_user_mastery(state["user_id"], topic, -0.1)
        return {
            "evaluation_feedback": (
                "USER_REQUESTED_HELP: Skip Socratic method. Explain directly."
            ),
            "action": "failed_needs_tutor",
        }

    retrieval = get_filtered_context(topic, query_text=current_question, top_k=4)
    context_text = "\n".join(
        [chunk.get("content", "") for chunk in retrieval["chunks"]]
    )

    completion = openai_client.beta.chat.completions.parse(
        model="gpt-4o",
        messages=[
            {
                "role": "system",
                "content": f"Grade based on textbook context: {context_text}",
            },
            {
                "role": "user",
                "content": (
                    f"Question: {current_question}\nUser Answer: {user_answer}"
                ),
            },
        ],
        response_format=EvaluationResult,
        temperature=0.0,
    )
    evaluation = completion.choices[0].message.parsed

    delta = (evaluation.score - 0.5) * 0.4
    new_mastery = current_mastery + delta
    get_db_client().update_user_mastery(state["user_id"], topic, delta)

    if evaluation.score >= 0.8:
        if new_mastery >= 0.8:
            action = "topic_mastered"
            status_msg = (
                "🎉 Excellent work! You've mastered this topic. Feel free to "
                "ask a final question, or select a new topic on the map."
            )
        else:
            action = "passed_awaiting_next"
            status_msg = (
                "✅ Correct! Great job. Type 'next' or 'ready' when you want "
                "another question to build your mastery."
            )
    else:
        action = "failed_needs_tutor"
        status_msg = ""

    messages_to_append = [f"System: Grading result - {evaluation.score * 100}%"]
    if status_msg:
        messages_to_append.append(status_msg)

    return {
        "evaluation_feedback": evaluation.feedback,
        "messages": messages_to_append,
        "action": action,
        "mastery_score": new_mastery,
    }


def tutor_node(state: AgentState) -> AgentState:
    """Provide targeted tutoring based on evaluation feedback.

    Args:
        state (AgentState): Current workflow state for the user.

    Returns:
        AgentState: Updated state with tutor response and routing action.
    """

    topic = state["assessing_topic_id"]
    feedback = state.get("evaluation_feedback", "")

    # Keep history short to avoid token bloat in long tutoring sessions.
    history = state.get("messages", [])[-6:]
    context_text = get_db_client().get_full_topic_content(topic)

    prompt = f"""You are an MML Tutor.
    Topic: {topic}
    History: {history}
    Context: {context_text}
    Feedback: {feedback}

    Rules:
    - No robotic empathy. Be highly concise.
    - BEHAVIORAL OVERRIDE: If the user says "I understand", "yes", or indicates they are ready to move on, DO NOT RECAP the math. DO NOT summarize the steps again. Simply say "Excellent. Let's test that." and immediately set issue_new_assessment=True.
    - Only provide step-by-step explanations if the user actually made a mistake or asked for help.

    STRICT MATHEMATICAL FORMATTING:
    - Use ONLY double dollar signs for block equations: $$x = \\frac{{-b}}{{2a}}$$
    - Use ONLY single dollar signs for inline math: $f(x) = ax^2 + bx + c$
    - NEVER use [ ], ( ), or \\( \\) delimiters.
    """

    completion = openai_client.beta.chat.completions.parse(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        response_format=TutorResponse,
        temperature=0.2,
    )
    response = completion.choices[0].message.parsed

    new_action = "ready_to_assess" if response.issue_new_assessment else "tutored"
    return {
        "messages": [response.message],
        "action": new_action,
    }


def route_initial_step(state: AgentState) -> str:
    """Select the first node based on the current action.

    Args:
        state (AgentState): Current workflow state for the user.

    Returns:
        str: Name of the node to execute next.
    """

    action = state.get("action")
    if action == "awaiting_user_answer":
        return "evaluator"
    if action == "tutored":
        return "tutor"
    if action == "passed_awaiting_next":
        return "assessor"
    if action == "topic_mastered":
        return "tutor"
    return "gatekeeper"


def route_after_evaluation(state: AgentState) -> str:
    """Route after evaluation to tutor or end state.

    Args:
        state (AgentState): Current workflow state for the user.

    Returns:
        str: Next node name or graph end marker.
    """

    return "tutor" if state["action"] == "failed_needs_tutor" else END


def route_after_tutor(state: AgentState) -> str:
    """Route after tutoring to assessment or end state.

    Args:
        state (AgentState): Current workflow state for the user.

    Returns:
        str: Next node name or graph end marker.
    """

    return "assessor" if state["action"] == "ready_to_assess" else END


def build_learning_graph() -> Any:
    """Build and compile the learning workflow graph.

    Args:
        None: This function does not accept arguments.

    Returns:
        Any: Compiled LangGraph workflow instance.
    """

    graph = StateGraph(AgentState)
    graph.add_node("gatekeeper", gatekeeper_node)
    graph.add_node("assessor", assessor_node)
    graph.add_node("evaluator", evaluator_node)
    graph.add_node("tutor", tutor_node)

    graph.set_conditional_entry_point(
        route_initial_step,
        {
            "gatekeeper": "gatekeeper",
            "evaluator": "evaluator",
            "tutor": "tutor",
            "assessor": "assessor",
        },
    )

    graph.add_edge("gatekeeper", "assessor")
    graph.add_edge("assessor", END)
    graph.add_conditional_edges(
        "evaluator", route_after_evaluation, {"tutor": "tutor", END: END}
    )
    graph.add_conditional_edges(
        "tutor", route_after_tutor, {"assessor": "assessor", END: END}
    )

    return graph.compile()