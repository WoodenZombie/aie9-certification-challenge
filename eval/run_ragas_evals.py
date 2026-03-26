"""Standalone RAGAS evaluation script for the AI Tutor RAG pipeline."""

from __future__ import annotations

from typing import Dict, List

import pandas as pd
from datasets import Dataset
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from ragas import evaluate
from ragas.metrics import answer_relevancy, faithfulness

from app.agents import openai_client
from app.database import get_db_client
from app.retrieval import get_filtered_context

TEST_QUESTIONS: List[Dict[str, str]] = [
    {
        "topic_id": "sec_1_1",
        "question": (
            "What is the difference between the mathematical and computer "
            "science view of a vector?"
        ),
    },
    {
        "topic_id": "sec_1_1",
        "question": (
            "Based on the text, why might a model that memorizes training data "
            "fail in practical applications?"
        ),
    },
    {
        "topic_id": "sec_1_1",
        "question": (
            "Explain the hill climbing analogy in the context of training a "
            "machine learning model."
        ),
    },
    {
        "topic_id": "sec_1_1",
        "question": (
            "What are the three main components of a machine learning system "
            "mentioned in the text?"
        ),
    },
    {
        "topic_id": "sec_1_1",
        "question": "How do we represent data so that a computer program can process it?",
    },
    {
        "topic_id": "sec_1_1",
        "question": (
            "Why is the word 'algorithm' considered slippery or ambiguous in "
            "machine learning?"
        ),
    },
    {
        "topic_id": "sec_1_1",
        "question": (
            "What is the primary purpose of a 'model' according to Chapter 1.1?"
        ),
    },
    {
        "topic_id": "sec_1_1",
        "question": (
            "What does 'training a system' actually mean in terms of internal "
            "parameters?"
        ),
    },
    {
        "topic_id": "sec_1_1",
        "question": "I don't understand what a predictor is. Can you explain?",
    },
    {
        "topic_id": "sec_1_1",
        "question": (
            "Just tell me the answer: do we want the model to perform well on "
            "training data or unseen data?"
        ),
    },
]


def build_system_prompt(topic: str, context_text: str) -> str:
    """Create the production tutor prompt for evaluation.

    Args:
        topic (str): Topic identifier for the prompt.
        context_text (str): Retrieved textbook context.

    Returns:
        str: Formatted system prompt for the tutor.
    """

    history: List[str] = []
    feedback = ""

    return f"""You are an MML Tutor.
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


def extract_context_texts(chunks: List[Dict[str, str]]) -> List[str]:
    """Extract content fields from retrieved chunks.

    Args:
        chunks (List[Dict[str, str]]): Retrieved chunk dictionaries.

    Returns:
        List[str]: Cleaned chunk contents.
    """

    return [chunk.get("content", "").strip() for chunk in chunks if chunk.get("content")]


def generate_answer(topic: str, question: str, context_text: str) -> str:
    """Generate a deterministic answer using the OpenAI client.

    Args:
        topic (str): Topic identifier for the prompt.
        question (str): Question to answer.
        context_text (str): Retrieved context for grounding.

    Returns:
        str: Generated answer text.
    """

    response = openai_client.chat.completions.create(
        model="gpt-4o",
        temperature=0.0,
        messages=[
            {"role": "system", "content": build_system_prompt(topic, context_text)},
            {"role": "user", "content": question},
        ],
    )
    return response.choices[0].message.content or ""


def build_dataset() -> Dataset:
    """Build the evaluation dataset by generating answers.

    Args:
        None: Uses the predefined test questions.

    Returns:
        Dataset: RAGAS-compatible dataset.
    """

    questions: List[str] = []
    answers: List[str] = []
    contexts: List[List[str]] = []

    for item in TEST_QUESTIONS:
        topic_id = item["topic_id"]
        question = item["question"]
        print(f"Retrieving & Generating for: '{question}'")

        retrieval = get_filtered_context(
            resolved_topic_id=topic_id,
            query_text="core concepts, definitions, formulas, and applied examples",
            top_k=4,
        )

        chunks = retrieval.get("chunks", [])
        context_texts = extract_context_texts(chunks)
        combined_context = "\n\n".join(context_texts)

        answer = generate_answer(topic_id, question, combined_context)

        questions.append(question)
        answers.append(answer)
        contexts.append(context_texts)

    return Dataset.from_dict(
        {
            "question": questions,
            "answer": answers,
            "contexts": contexts,
        }
    )


def main() -> None:
    """Run the RAGAS evaluation workflow and persist results.

    Args:
        None: Uses default question set and model settings.

    Returns:
        None: Writes evaluation results to a CSV file.
    """

    print("Starting RAGAS Evaluation (n=10)...")

    ragas_dataset = build_dataset()
    print("\nRunning Metrics: Faithfulness and Answer Relevancy...")

    eval_llm = ChatOpenAI(model="gpt-4o", temperature=0.0)
    eval_embeddings = OpenAIEmbeddings(model="text-embedding-3-small")

    result = evaluate(
        ragas_dataset,
        metrics=[faithfulness, answer_relevancy],
        llm=eval_llm,
        embeddings=eval_embeddings,
    )

    print("\nEvaluation Complete!")
    print(result)

    try:
        result_df = result.to_pandas()
    except AttributeError:
        result_df = pd.DataFrame([result])

    result_df.to_csv("ragas_tutor_eval_results.csv", index=False)
    print("Saved detailed report to ragas_tutor_eval_results.csv")

    get_db_client().close()


if __name__ == "__main__":
    main()