import importlib.util
from pathlib import Path

_eval_path = Path(__file__).parent.parent / "constraint-evaluator" / "evaluate.py"
_eval_spec = importlib.util.spec_from_file_location("evaluate", _eval_path)
_eval_module = importlib.util.module_from_spec(_eval_spec)
_eval_spec.loader.exec_module(_eval_module)

evaluate = _eval_module.evaluate

def test_evaluate_acceptance():
    requirement = {
        "requirement_id": "req-001",
        "workload_id": "wl-001",
        "max_p95_latency_ms": 500.0,
        "max_p99_latency_ms": 800.0,
        "min_throughput_rps": 20.0,
        "max_cost_per_1k_requests_usd": 0.05,
        "current_config_id": None
    }
    
    # 1. Passes all checks
    bench_pass = {
        "config_id": "config-pass",
        "status": "completed",
        "latency_ms": {"p50": 200.0, "p95": 400.0, "p99": 600.0, "mean": 250.0},
        "throughput_rps": 30.0
    }
    cost_pass = {"cost_per_request_usd": 0.00002} # $0.02 / 1k req
    
    res_pass = evaluate(requirement, bench_pass, cost_pass)
    assert res_pass["valid"] is True
    assert len(res_pass["violations"]) == 0
    
    # 2. Fails exactly 1 check (p95 latency 650 > 500)
    bench_fail_1 = {
        "config_id": "config-fail-1",
        "status": "completed",
        "latency_ms": {"p50": 300.0, "p95": 650.0, "p99": 750.0, "mean": 350.0},
        "throughput_rps": 25.0
    }
    cost_fail_1 = {"cost_per_request_usd": 0.00002}
    
    res_fail_1 = evaluate(requirement, bench_fail_1, cost_fail_1)
    assert res_fail_1["valid"] is False
    assert len(res_fail_1["violations"]) == 1
    assert "p95_latency" in res_fail_1["violations"][0]
    
    # 3. Fails 2 checks (p95 latency 650 > 500 AND throughput 15 < 20)
    bench_fail_2 = {
        "config_id": "config-fail-2",
        "status": "completed",
        "latency_ms": {"p50": 300.0, "p95": 650.0, "p99": 750.0, "mean": 350.0},
        "throughput_rps": 15.0
    }
    cost_fail_2 = {"cost_per_request_usd": 0.00002}
    
    res_fail_2 = evaluate(requirement, bench_fail_2, cost_fail_2)
    assert res_fail_2["valid"] is False
    assert len(res_fail_2["violations"]) == 2
    viol_str = " ".join(res_fail_2["violations"])
    assert "p95_latency" in viol_str
    assert "throughput" in viol_str
