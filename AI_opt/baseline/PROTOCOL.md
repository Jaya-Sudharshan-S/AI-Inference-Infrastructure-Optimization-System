# Traditional Manual Infrastructure Optimization Protocol

**Protocol Version:** 1.0.0

## Purpose
This document defines the standard manual workflow that a human infrastructure engineer follows to select, benchmark, and evaluate vLLM deployment configurations on AWS GPU instances.

## Manual Steps

### 1. Requirements & Workload Review
- Inspect `workload_spec` (target RPS, concurrency, token distributions, dataset).
- Inspect `requirement_spec` (max p95 latency, min throughput, max cost).

### 2. Candidate Selection (Experience-Based Narrowing)
- Select 3 to 5 candidate configurations from the candidate space using engineering intuition (e.g., starting with the cheapest single-GPU instance `g4dn.xlarge`, testing AWQ or INT8 quantization variants, and scaling to `g5.xlarge` if latency constraints are tight).

### 3. Execution & Measurement
- For each selected candidate, run the benchmark engine (`run_benchmark`) to measure latency (p50, p95, p99), throughput (RPS), and resource utilization.
- Record warm-up exclusion and measurement duration.

### 4. Cost Calculation
- Query current AWS spot prices for the evaluated instance types.
- Manually calculate hourly costs (instance rate × replicas) and compute cost per 1,000 requests based on observed RPS:
  $$\text{Cost per 1k req} = \frac{\text{Effective Hourly Cost}}{3600 \times \text{Measured RPS}} \times 1000$$

### 5. SLA & Constraint Checking
- Verify whether the measured p95 latency $\le \text{max\_p95\_latency\_ms}$.
- Verify whether measured throughput $\ge \text{min\_throughput\_rps}$.
- Record any violations.

### 6. Decision & Final Selection
- From the valid benchmarked configurations, select the configuration with the lowest cost per 1k requests.
- Log decision notes and complete the baseline tracking session.
