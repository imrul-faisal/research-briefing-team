### Introduction

Large Language Model (LLM) agents deployed in production environments execute complex, multi-step autonomous tasks via shell access, APIs, and web tools. However, their core capability to interpret natural language instructions exposes them to prompt injection vulnerabilities. Because models process developer logic and untrusted inputs within the same context, they remain highly susceptible to manipulation.

---

### Mechanisms and Threat Vectors

Prompt injection attacks succeed primarily because LLMs process system instructions and user data within a continuous token stream, failing to separate trusted developer logic from untrusted input directives (StruQ, 2024). Automated frameworks exploit this instruction-following behavior to trick applications into prioritizing attacker-controlled content over original requests (Liu et al., 2024). Key agent threat vectors include unauthorized compliance with non-owner instructions, sensitive data disclosure, identity spoofing, and cross-agent propagation (Maiti, 2026).

---

### Compromising Third-Party Data Retrieval and Tool-Use

Indirect prompt injection severely compromises tool-augmented workflows when agents interact with external data—such as user documents, web pages, and API results (SecAlign, 2024). Adversaries embed malicious prompts inside these external sources. Tool-augmented agents then blindly incorporate this content into their conversation histories as trusted observations, allowing injected payloads to override system instructions and execute unauthorized actions (ClawGuard, 2026).

---

### Defense Mechanisms and Frameworks

Securing LLM agents requires multi-layered architectural and training defenses:
* **Architectural Separation:** *StruQ* introduces structured queries to help models cleanly separate system instructions from untrusted inputs (Chen et al., 2024).
* **Alignment Optimization:** *SecAlign* applies preference optimization to train LLMs to securely handle external sources and resist adversarial instructions (Chen et al., 2024).
* **Runtime Filtering:** Frameworks like *ClawGuard* enforce user-confirmed rule sets at tool-call boundaries (Zhao et al., 2026), while auxiliary classifiers (such as LSTMs and random forests) intercept malicious prompts before they reach the core LLM (Shaheer et al., 2025).

---

### References

* **StruQ: Defending Against Prompt Injection with Structured Queries** (2024, arXiv:2402.06363v2)
* **Automatic and Universal Prompt Injection Attacks against Large Language Models** (2024, arXiv:2403.04957v1)
* **SecAlign: Defending Against Prompt Injection with Preference Optimization** (2024, arXiv:2410.05451v3)
* **Detecting Prompt Injection Attacks Against Application Using Classifiers** (2025, arXiv:2512.12583v1)
* **Caging the Agents: A Zero Trust Security Architecture for Autonomous AI in Healthcare** (2026, arXiv:2603.17419v1)
* **ClawGuard: A Runtime Security Framework for Tool-Augmented LLM Agents Against Indirect Prompt Injection** (2026, arXiv:2604.11790v2)