### Introduction
In long-horizon scenarios (e.g., agentic coding, computer use), static context windows hinder Large Language Model (LLM) agents. Robust memory architectures are required to continuously accumulate, manage, and selectively retrieve information across extended interactions.

---

### Architectures and Taxonomies for Agent Memory
Agent memory systems are shifting from fragmented, heuristic controllers to unified management frameworks (Huang et al., 2026). While short-term working memory (STM) and long-term memory (LTM) were historically isolated, frameworks like Agentic Memory (AgeMem) integrate both directly into the agent policy via tool-based memory operations (Yu et al., 2026). Enterprise architectures further segment memory into dedicated layers for task state persistence, cross-session user preference recovery, and procedural knowledge accumulation (Alake et al., 2026).

### Persistent Storage and Retrieval via RAG and Vector Databases
Database-native substrates extend persistent storage beyond basic document lookup (Alake et al., 2026):
* **Database-Native Substrates:** Systems like Oracle Agent Memory govern durable state scoping, handle low-latency retrieval constraints, and manage dynamic updates or removals (Alake et al., 2026).
* **Memory-as-a-Tool:** Transient reasoning and critiques are amortized into reusable guidelines via agent-controlled tool calls (Gallego, 2026).
* **Below-the-Prompt Persistence:** To bypass edge device RAM and context limits, quantized KV caches (e.g., Q4) are persisted to disk and reloaded directly into attention layers, avoiding redundant prefill computations (Shkolnikov, 2026).
* **Privacy Risks:** Accumulating sensitive user interactions exposes agents to membership inference attacks (Chen et al., 2026).

### Evaluation Benchmarks, Forgetting, and Context Challenges
Mainstream evaluations rely on monolithic end-to-end task metrics (e.g., F1, BLEU), obscuring system-level operational costs, lifecycle governance, and module trade-offs (Zhou et al., 2026). To address selective retention, frameworks like the Memory-Aware Retention Schema (MaRS) utilize theoretically-grounded benchmarks to assess long-term retention and controlled forgetting without sacrificing task coherence (Alqithami, 2025). Balancing dynamic state revision with strict operational boundaries remains critical.

---

### References
* A Survey of Agent Memory in the Second Half (2026, arXiv:2602.06052v4)
* Agentic Memory: Learning Unified LTM/STM Management (2026, arXiv:2601.01885v3)
* Oracle Agent Memory as an Enterprise Memory Substrate (2026, arXiv:2607.13157v1)
* Distilling Feedback into Memory-as-a-Tool (2026, arXiv:2601.05960v2)
* Agent Memory Below the Prompt: Persistent Q4 KV Cache (2026, arXiv:2603.04428v1)
* MRMMIA: Membership Inference Attacks on Memory (2026, arXiv:2605.27825v1)
* Forgetful but Faithful: Cognitive Memory Architecture (2025, arXiv:2512.12856v1)
* Are We Ready For An Agent-Native Memory System? (2026, arXiv:2606.24775v1)