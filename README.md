# UAV Agent Framework

A modular agentic AI framework for generating, executing, and verifying UAV simulations from natural language instructions.

The project aims to simplify UAV simulation and testing by connecting large language models with Gazebo, PX4, and eventually ns-3. The framework is designed to support UAV swarm research, automated simulation testing, and cybersecurity experimentation.

## Current Features

- Modular agent architecture with support for different language models.
- Local LLM integration through Ollama.
- Structured planning and tool execution.
- Feedback-based planning and execution repair.
- Automated Gazebo world generation.
- PX4 software-in-the-loop (SITL) integration.
- Combined Gazebo and PX4 simulation management.
- Runtime verification of world identity, vehicle identity, and vehicle count.
- Gazebo communication topic verification.
- PX4 sensor availability and freshness verification.
- Automated experiment execution and structured result collection.

## Architecture

The framework follows a closed-loop agent architecture:

**Plan → Act → Observe → Verify → Repair**

The agent converts natural language instructions into structured actions, executes available tools, and evaluates the results. Verification feedback can be used to identify failures and guide subsequent repair attempts.

The simulation and verification components are kept separate from the language model to provide independent runtime evidence.

## Technologies

| Technology | Purpose |
|---|---|
| Python | Framework development |
| Gazebo | Physical simulation |
| PX4 | UAV flight control and SITL |
| Ollama | Local language model execution |
| pytest | Automated testing |
| ns-3 | Planned network simulation |

## Testing and Validation

The framework currently has 426 passing automated tests.

Live simulation testing includes:

- Repeated Gazebo and PX4 simulation launches.
- Verification of six required PX4 sensor topics.
- Detection of incorrect world and vehicle configurations.
- Detection of missing communication topics and sensor data.
- Verification of stopped simulations.
- Simulation shutdown and process cleanup.

All seven combined live verification experiments have passed. Experiment results are recorded in JSON format for analysis and reproducibility.

## Research Direction

This project investigates how agentic AI can improve the generation, execution, verification, and repair of UAV simulation scenarios.

Future experiments will evaluate whether
