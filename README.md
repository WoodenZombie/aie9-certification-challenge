# Knowledge Graph Learner (AI Tutor)

**A multi-agent, GraphRAG-powered tutoring system that teaches Mathematics for Machine Learning using strict pedagogical guardrails.**

![Python](https://img.shields.io/badge/Python-3.14+-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.135+-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-purple)
![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o-412991?logo=openai&logoColor=white)
![Neo4j](https://img.shields.io/badge/Neo4j-GraphRAG-008CC1?logo=neo4j&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-5-646CFF?logo=vite&logoColor=white)
![Tailwind](https://img.shields.io/badge/Tailwind_CSS-3-06B6D4?logo=tailwindcss&logoColor=white)
![Pytest](https://img.shields.io/badge/Pytest-8-0A9EDC?logo=pytest&logoColor=white)
![RAGAS](https://img.shields.io/badge/RAGAS-Evaluation-FF6F61)

## Overview: Why Textbook RAG Fails

Standard RAG pipelines struggle with textbooks because Top-K chunking often **truncates proofs and formulas**, and narrow context windows create **hallucinated derivations** that drift from the source. This project solves the problem by combining **GraphRAG with bounded textbook sections** and a **multi-agent state machine** that enforces pedagogy and mastery before progressing.

- **GraphRAG (Neo4j AuraDB)** retrieves full, bounded textbook sections linked by `ABOUT_TOPIC` edges.
- **LangGraph multi-agent routing** ensures users only receive answers after mastery checks and assessments.
- **Strict tutoring guardrails** keep responses grounded and Socratic, reducing over-explanation and misinformation.

## Architecture

**LangGraph Agent Flow**

```
User
  ↓
Gatekeeper → checks mastery prerequisites in Neo4j (blocks advanced topics)
  ↓
Assessor   → generates isomorphic assessment from textbook section
  ↓
Evaluator  → grades open-ended answer (LLM-as-judge, 0.0–1.0)
  ↓
Tutor      → Socratic tutoring + behavioral override
```

**Data & Retrieval Flow**

- Neo4j stores textbook Topics and Chunks, connected via `ABOUT_TOPIC` edges.
- Retrieval returns **full bounded sections** instead of Top-K fragments.
- The Tutor consumes only verified, section-grounded context.

## Key Features

1. **Multi-Agent Flow:** 4-node LangGraph system (`Gatekeeper → Assessor → Evaluator → Tutor`).
2. **Prerequisite Enforcement:** Gatekeeper blocks advanced content until prerequisites are mastered.
3. **Isomorphic Assessment:** Dynamic math problems with identical structure, different numbers/scenarios.
4. **Pedagogical Guardrails:** Socratic tutoring with a behavioral override and LLM-as-judge grading (0.0–1.0).
5. **Quantitative Evaluation:** RAGAS-driven faithfulness to reduce hallucinations and maintain groundedness.

## Tech Stack

- **Backend:** Python, FastAPI, LangGraph, OpenAI (GPT-4o)
- **Database / Retrieval:** Neo4j AuraDB (GraphRAG)
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, `react-markdown`, `rehype-katex`
- **Evaluation & Testing:** Pytest, RAGAS

## Quantitative Evaluations

- **Deterministic routing tests** with Pytest ensure state machine behavior stays correct over time.
- **RAGAS (Faithfulness & Answer Relevancy)** validates end-to-end grounding and reduces hallucinations.
- Evaluation artifacts live in `eval/`, including `run_ragas_evals.py` and the results CSV.

## Local Setup & Installation

### 1) Clone the repository

```bash
git clone https://github.com/WoodenZombie/aie9-certification-challenge.git
cd aie9-certification-challenge
```

### 2) Backend setup (FastAPI + LangGraph)

```bash
poetry install
```

Create a `.env` file in the project root:

```bash
OPENAI_API_KEY=your_openai_key
NEO4J_URI=your_neo4j_uri
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_password
NEO4J_DATABASE=neo4j
```

Run the backend:

```bash
poetry run uvicorn app.main:app --reload
```

### 3) Frontend setup (Vite + React)

```bash
cd frontend
npm install
npm run dev
```

### 4) Tests & evaluation

```bash
poetry run pytest
poetry run python eval/run_ragas_evals.py
```

---
