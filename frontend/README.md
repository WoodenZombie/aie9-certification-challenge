# Knowledge Graph Learner Frontend (Scaffold)

This is a minimal Vite + React + TypeScript scaffold for the Knowledge Graph Learner UI.

## Included so far
- Split-pane layout with a Knowledge Map and Tutor chat panel.
- React Flow knowledge graph with a hardcoded chapter, two sections, and a prerequisite edge.
- Zustand store with the required `AgentState` shape.

## Next steps
- Wire in API calls to the FastAPI backend.
- Replace hardcoded graph data with Neo4j-backed data.
- Extend chat flow to consume agent responses.
