import os
import importlib.util
from pathlib import Path

_cost_path = Path(__file__).parent.parent / "cost-model" / "cost.py"
_cost_spec = importlib.util.spec_from_file_location("cost", _cost_path)
_cost_module = importlib.util.module_from_spec(_cost_spec)
_cost_spec.loader.exec_module(_cost_module)

compute_cost = _cost_module.compute_cost

def test_compute_cost_acceptance():
    os.environ["MOCK_PRICING"] = "true"
    
    sample_config = {
        "config_id": "none-g5.xlarge-r2-base",
        "model": "Qwen/Qwen2.5-1.5B-Instruct",
        "quantization": "none",
        "instance_type": "g5.xlarge", # Spot rate fallback: 0.3018
        "gpu_count": 1,
        "replicas": 2,
        "max_num_seqs": 128,
        "max_concurrent_requests": 64
    }
    
    sample_benchmark_result = {
        "config_id": "none-g5.xlarge-r2-base",
        "run_id": "run-12345",
        "timestamp": "2026-09-20T12:00:00Z",
        "warm_up_requests_excluded": 100,
        "measured_requests": 500,
        "latency_ms": {"p50": 120.0, "p95": 180.0, "p99": 220.0, "mean": 130.0},
        "time_to_first_token_ms": {"p50": 50.0, "p95": 80.0},
        "throughput_rps": 40.0,
        "tokens_per_sec": 2560.0,
        "gpu_utilization_pct": 85.0,
        "gpu_memory_used_gb": 7.2,
        "error_rate": 0.0,
        "model_load_time_excluded": True,
        "status": "completed",
        "engine": "vllm",
        "engine_version": "0.11.0",
        "region": "us-east-1"
    }
    
    record = compute_cost(sample_config, sample_benchmark_result)
    
    # Spreadsheet-style manual recomputation:
    # 1. Spot rate per instance: 0.3018 USD/hr
    # 2. Replicas: 2
    # 3. Effective hourly rate: 0.3018 * 2 = 0.6036 USD/hr
    # 4. Hourly rate per sec: 0.6036 / 3600 = 0.00016766666 USD/sec
    # 5. Throughput: 40.0 req/sec
    # 6. Cost per request: 0.00016766666 / 40.0 = 0.0000041916666 USD/req
    
    expected_instance_hourly = 0.3018
    expected_effective_hourly = expected_instance_hourly * 2
    expected_cost_per_request = (expected_effective_hourly / 3600.0) / 40.0
    
    assert abs(record["effective_hourly_usd"] - expected_effective_hourly) < 1e-4
    assert abs(record["cost_per_request_usd"] - expected_cost_per_request) < 1e-6
    assert record["config_id"] == "none-g5.xlarge-r2-base"
