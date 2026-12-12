Here are findings on the computational overhead and scalability limitations of implementing multi-agent debate for complex reasoning tasks:

* **ProgRouter: Online Progress-Guided Orchestration for Multi-Agent LLM Workflows under Quality-Cost Tradeoffs** (2026, arXiv:2608.25992v2)  
  This paper shows that multi-agent LLM workflows incur substantial operating costs driven by repeated LLM invocations and long-horizon context accumulation, requiring online orchestration to balance quality against token costs.
* **iMAD: Intelligent Multi-Agent Debate for Efficient and Accurate LLM Inference** (2025, arXiv:2511.11306v2)  
  This work demonstrates that triggering multi-agent debate uniformly for every query is computationally inefficient due to heavy token costs, and that unconditional debate can sometimes degrade performance by unnecessarily overturning correct initial answers.
* **Efficient LLM Safety Evaluation through Multi-Agent Debate** (2025, arXiv:2511.06396v3)  
  This paper highlights that while structured multi-agent debate improves reliability and reasoning performance, using large backbone models across multiple interacting agents remains expensive, motivating methods to maintain accuracy while keeping backbone sizes and query costs modest.