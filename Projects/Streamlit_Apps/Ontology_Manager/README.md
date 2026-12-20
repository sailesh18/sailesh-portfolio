# Ontology Manager

A visual knowledge-base designer + topic-routed business agent, deployed as a Databricks App.

## Tabs

**Designer** — draw the knowledge graph: add **Topic** nodes (knowledge levels) and **Agent-instruction** nodes, link them into a hierarchy (drag a node's right dot onto another node), and attach documents (OKF / JSON / MD / TXT) to any node from its drawer. Instruction-node text becomes the agent's system prompt. Everything is embedded as you build and persists in the Unity Catalog volume `workspace.default.ontology_store` (kb.json + raw uploads).

**Chat** — ask the business agent. Each question is matched to a topic, the graph is walked down and every document underneath is fed to the LLM. The routing panel beside every answer shows the matched topic path, the highlighted mini-graph and the ranked docs — exactly what the agent received and how it was fed.

## Setup

* Embeddings: `workspace.default.databricks-qwen3-embedding-0-6b` (EXECUTE granted to the app service principal).
* Chat: `system.ai` models (may 403 for the app identity — serve your own model in Unity Gateway, grant EXECUTE, and set it under "Custom model service" in the sidebar).
* The app identity needs READ/WRITE VOLUME on `workspace.default.ontology_store`.

Run: `streamlit run app.py` (see `app.yaml`).
