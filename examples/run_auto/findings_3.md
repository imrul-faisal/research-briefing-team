Here are the findings regarding architectural strategies and prompting techniques that improve the reliability and accuracy of tool integration in LLM agents, based on retrieved literature:

* **ToolRegistry: A Protocol-Agnostic Tool Management Library for Function-Calling LLMs** (2025, arXiv:2507.10593v3)  
  *Shows that explicitly treating every LLM tool call as a standardized remote procedure call (RPC) via unified tool stubs and registry runtimes simplifies transport, schema generation, and tool dispatch across heterogeneous protocols.*
* **Calibration is the Bottleneck: An Action-Class Diagnostic of Multi-Turn Tool-Calling** (2026, arXiv:2609.00949v2)  
  *Demonstrates that decomposing multi-turn tool-calling failures into action-class miscalibration and execution failure diagnoses helps pinpoint where agent architectures break down during complex interactions.*
* **Taming Silent Failures: A Framework for Verifiable AI Reliability** (2025, arXiv:2510.22224v1)  
  *Introduces a framework combining offline formal synthesis with online runtime monitoring to create a verifiable safety net and improve the reliability of opaque AI components in execution loops.*