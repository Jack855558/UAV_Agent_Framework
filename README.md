# UAV Agent Framework

A modular framework for automating UAV swarm simulations using large language models.

## About

Setting up UAV swarm simulations often requires manual configuration across multiple simulation tools. This project explores how an AI agent can automate that process by translating natural-language instructions into simulation configurations, executing them, and correcting errors based on simulation feedback.

The project focuses on simulation automation, reliability, reproducibility, and UAV swarm cybersecurity research.

## Features

- Natural-language simulation planning
- Modular LLM support
- Automated tool execution
- Plan validation and simulation verification
- Feedback-based error correction
- Structured execution logging

## Architecture

The framework follows a closed-loop approach:

**Plan > Act > Observe > Verify > Repair**

Each component is designed to be modular, allowing different language models, simulation tools, and verification methods to be integrated independently.

## Technologies

- Python
- Ollama
- Qwen2.5
- pytest

## Future Development

- Gazebo and PX4 integration
- Multi-UAV swarm simulations
- ns-3 network simulation
- UAV swarm cybersecurity testing
- MCP, RAG, skills, and memory
- Interactive simulation interface

## Project Status

This project is currently under active development. The existing prototype supports LLM-based planning, validation, execution, and error correction within a mock simulation environment. Full simulator integration and experimental evaluation are ongoing research objectives.