Based on recent literature regarding LLM agent memory mechanisms and retrieval-augmented architectures, here are the findings addressing how RAG and vector databases facilitate persistent memory storage and retrieval:

* **Oracle Agent Memory as an Enterprise Memory Substrate for Long-Horizon AI Agents** (2026, arXiv:2607.13157v1)  
  * *Finding:* Long-horizon AI agents require memory layers built on database-native substrates to determine durable state, scope user-specific facts, and manage retrieval under strict latency constraints.
* **Distilling Feedback into Memory-as-a-Tool** (2026, arXiv:2601.05960v2)  
  * *Finding:* Transient reasoning and critiques can be amortized and converted into retrievable guidelines via agent-controlled tool calls and file-based memory systems.
* **Agent Memory Below the Prompt: Persistent Q4 KV Cache for Multi-Agent LLM Inference on Edge Devices** (2026, arXiv:2603.04428v1)  
  * *Finding:* Multi-agent systems can overcome device RAM and context window limitations by persisting and reloading quantized key-value (KV) caches directly into the attention layer, bypassing costly re-prefill computations.
* **MRMMIA: Membership Inference Attacks on Memory in Chat Agents** (2026, arXiv:2605.27825v1)  
  * *Finding:* Persistent agent memory stores sensitive user-agent interactions, retrieved facts, and preferences, creating privacy vulnerabilities through membership inference risks on stored memory units.