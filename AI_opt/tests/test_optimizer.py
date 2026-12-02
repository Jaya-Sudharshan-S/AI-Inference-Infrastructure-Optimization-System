import importlib.util
from pathlib import Path

_opt_path = Path(__file__).parent.parent / "optimizer" / "optimize.py"
_opt_spec = importlib.util.spec_from_file_location("optimize", _opt_path)
_opt_module = importlib.util.module_from_spec(_opt_spec)
_opt_spec.loader.exec_module(_opt_module)

optimize = _opt_module.optimize

def test_optimizer_acceptance():
    evals_5 = [
        {
            "config_id": "cfg-1-invalid-cheap",
            "requirement_id": "req-1",
            "valid": False,
            "violations": ["p95_latency 600ms exceeds limit 500ms"],
            "measured_p95_latency_ms": 600.0,
            "measured_throughput_rps": 10.0,
            "measured_cost_per_1k_requests_usd": 0.01
        },
        {
            "config_id": "cfg-2-valid-medium",
            "requirement_id": "req-1",
            "valid": True,
            "violations": [],
            "measured_p95_latency_ms": 400.0,
            "measured_throughput_rps": 25.0,
            "measured_cost_per_1k_requests_usd": 0.03
        },
        {
            "config_id": "cfg-3-valid-cheapest",
            "requirement_id": "req-1",
            "valid": True,
            "violations": [],
            "measured_p95_latency_ms": 450.0,
            "measured_throughput_rps": 20.0,
            "measured_cost_per_1k_requests_usd": 0.02 # CHEAPEST VALID
        },
        {
            "config_id": "cfg-4-valid-fast-expensive",
            "requirement_id": "req-1",
            "valid": True,
            "violations": [],
            "measured_p95_latency_ms": 200.0,
            "measured_throughput_rps": 50.0,
            "measured_cost_per_1k_requests_usd": 0.05
        },
        {
            "config_id": "cfg-5-invalid",
            "requirement_id": "req-1",
            "valid": False,
            "violations": ["throughput low"],
            "measured_p95_latency_ms": 300.0,
            "measured_throughput_rps": 5.0,
            "measured_cost_per_1k_requests_usd": 0.015
        }
    ]
    
    res = optimize(evals_5)
    assert res["recommended_config_id"] == "cfg-3-valid-cheapest"
    assert "cfg-3-valid-cheapest" in res["pareto_set"]
    assert "cfg-4-valid-fast-expensive" in res["pareto_set"] # faster, though more expensive
    
    # 2. Test set with zero valid configs
    evals_zero_valid = [
        {
            "config_id": "cfg-1",
            "requirement_id": "req-1",
            "valid": False,
            "violations": ["error"],
            "measured_p95_latency_ms": 700.0,
            "measured_throughput_rps": 5.0,
            "measured_cost_per_1k_requests_usd": 0.04
        }
    ]
    
    res_zero = optimize(evals_zero_valid)
    assert res_zero["recommended_config_id"] is None
    assert len(res_zero["pareto_set"]) == 0
