# AI Inference Infrastructure Optimization System (MVP)

Automated optimization system for benchmarking real vLLM deployment configurations on AWS GPU spot instances, evaluating constraints, selecting cost-optimal candidates, and comparing results against manual/traditional engineering workflows.

## Directory Structure

- `/schemas` — JSON Schema specifications for all system inputs, benchmarks, evaluations, baseline logs, and reports.
- `/config-generator` — Candidate configuration grid generation and Stage-1 memory/compatibility filtering.
- `/benchmark-engine` — Benchmark execution engine managing EC2 spot instances, vLLM servers, multi-replica routing, warm-up, and continuous early stopping.
- `/benchmark-store` — DynamoDB persistence layer for canonical and raw benchmark results.
- `/cost-model` — AWS Pricing API and Spot Price History integration for real-time cost calculation.
- `/constraint-evaluator` — Constraint evaluation engine checking latency, throughput, and cost limits.
- `/optimizer` — Filter and cost-sorting optimization logic with Pareto set calculation.
- `/recommender` — Recommendation text generator matching exact reporting template contracts.
- `/baseline` — Protocol documentation and interactive logger for traditional human-in-the-loop engineering baselines.
- `/comparison` — Experiment comparison engine generating quantitative comparison tables.
- `/orchestration` — End-to-end CLI orchestrator (`run.py`), budget guardrails, and IAM policies.
- `/tests` — Pytest suite covering all components.

## Environment Variables

- `AWS_REGION`: Default AWS Region (defaults to `us-east-1` if unset).
- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`: Standard AWS credentials (or use instance IAM roles).

## Running the System

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Execute Optimization Run (Pass 1)**:
   ```bash
   python orchestration/run.py --workload orchestration/examples/workload.json --requirement orchestration/examples/requirement.json --budget-cap 50
   ```

3. **Execute Interactive Baseline Run**:
   ```bash
   python baseline/logger.py --requirement-id req-001
   ```

4. **Re-run Orchestrator to Generate Comparison (Pass 2)**:
   ```bash
   python orchestration/run.py --workload orchestration/examples/workload.json --requirement orchestration/examples/requirement.json --budget-cap 50
   ```
