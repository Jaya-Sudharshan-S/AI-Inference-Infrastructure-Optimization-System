import os
import importlib.util
from pathlib import Path

_engine_path = Path(__file__).parent.parent / "benchmark-engine" / "engine.py"
_engine_spec = importlib.util.spec_from_file_location("engine", _engine_path)
_engine_module = importlib.util.module_from_spec(_engine_spec)
_engine_spec.loader.exec_module(_engine_module)

_router_path = Path(__file__).parent.parent / "benchmark-engine" / "router.py"
_router_spec = importlib.util.spec_from_file_location("router", _router_path)
_router_module = importlib.util.module_from_spec(_router_spec)
_router_spec.loader.exec_module(_router_module)

run_benchmark = _engine_module.run_benchmark
ReplicaRouter = _router_module.ReplicaRouter

def test_benchmark_engine_reproducibility():
    os.environ["MOCK_BENCHMARK"] = "true"
    
    sample_config = {
        "config_id": "none-g5.xlarge-r1-base",
        "model": "Qwen/Qwen2.5-1.5B-Instruct",
        "quantization": "none",
        "instance_type": "g5.xlarge",
        "gpu_count": 1,
        "replicas": 1,
        "max_num_seqs": 128,
        "max_concurrent_requests": 64
    }
    
    sample_workload = {
        "workload_id": "wl-001",
        "model": "Qwen/Qwen2.5-1.5B-Instruct",
        "task_type": "chat",
        "request_rate_rps": 10,
        "concurrency": 50,
        "input_tokens": {"p50": 128, "p95": 512},
        "output_tokens": {"p50": 64, "p95": 256},
        "traffic_pattern": "steady",
        "dataset_name": "sharegpt",
        "random_seed": 42
    }
    
    sample_requirement = {
        "requirement_id": "req-001",
        "workload_id": "wl-001",
        "max_p95_latency_ms": 500,
        "max_p99_latency_ms": None,
        "min_throughput_rps": 20,
        "max_cost_per_1k_requests_usd": None,
        "current_config_id": "none-g4dn.xlarge-r1-base"
    }
    
    res1 = run_benchmark(sample_config, sample_workload, sample_requirement)
    res2 = run_benchmark(sample_config, sample_workload, sample_requirement)
    
    p95_1 = res1["latency_ms"]["p95"]
    p95_2 = res2["latency_ms"]["p95"]
    
    variation = abs(p95_1 - p95_2) / p95_1
    assert variation < 0.15, f"Reproducibility check failed! Variation = {variation}"
    
    assert res1["warm_up_requests_excluded"] > 0
    assert res1["model_load_time_excluded"] is True
    assert res1["status"] in ("completed", "invalid_early_stopped", "benchmark_failed")

def test_router_instantiation():
    router = ReplicaRouter(["http://127.0.0.1:8000"], port=9999)
    router.start()
    assert router.httpd is not None
    router.stop()
    assert router.httpd is None
