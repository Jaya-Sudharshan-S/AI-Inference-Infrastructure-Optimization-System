import importlib.util
from pathlib import Path

_rec_path = Path(__file__).parent.parent / "recommender" / "recommend.py"
_rec_spec = importlib.util.spec_from_file_location("recommend", _rec_path)
_rec_module = importlib.util.module_from_spec(_rec_spec)
_rec_spec.loader.exec_module(_rec_module)

generate_recommendation = _rec_module.generate_recommendation

def test_generate_recommendation_acceptance():
    requirement = {
        "requirement_id": "req-001",
        "workload_id": "wl-001",
        "max_p95_latency_ms": 500.0,
        "max_p99_latency_ms": None,
        "min_throughput_rps": 20.0,
        "max_cost_per_1k_requests_usd": None,
        "current_config_id": "cfg-current"
    }
    
    evaluations = [
        {
            "config_id": "cfg-rejected-1",
            "requirement_id": "req-001",
            "valid": False,
            "violations": ["p95_latency 640.0ms exceeds limit 500.0ms"],
            "measured_p95_latency_ms": 640.0,
            "measured_throughput_rps": 15.0,
            "measured_cost_per_1k_requests_usd": 0.015
        },
        {
            "config_id": "cfg-recommended",
            "requirement_id": "req-001",
            "valid": True,
            "violations": [],
            "measured_p95_latency_ms": 350.0,
            "measured_throughput_rps": 30.0,
            "measured_cost_per_1k_requests_usd": 0.025
        },
        {
            "config_id": "cfg-expensive-valid",
            "requirement_id": "req-001",
            "valid": True,
            "violations": [],
            "measured_p95_latency_ms": 250.0,
            "measured_throughput_rps": 40.0,
            "measured_cost_per_1k_requests_usd": 0.050
        },
        {
            "config_id": "cfg-current",
            "requirement_id": "req-001",
            "valid": True,
            "violations": [],
            "measured_p95_latency_ms": 450.0,
            "measured_throughput_rps": 22.0,
            "measured_cost_per_1k_requests_usd": 0.050 # $0.05 vs $0.025 = 50% savings
        }
    ]
    
    optimizer_output = {
        "recommended_config_id": "cfg-recommended",
        "pareto_set": ["cfg-recommended", "cfg-expensive-valid"]
    }
    
    # Case (a): current_config_id is set
    rec_a = generate_recommendation(requirement, evaluations, optimizer_output, current_config_id="cfg-current")
    summary_a = rec_a["summary_text"]
    
    assert "$0.0250" in summary_a or "0.025" in summary_a
    assert "p95_latency 640.0ms exceeds limit 500.0ms" in summary_a
    assert rec_a["cost_savings_vs_current_pct"] == 50.0
    assert "50.0% cheaper" in summary_a
    
    # Case (b): current_config_id is null
    rec_b = generate_recommendation(requirement, evaluations, optimizer_output, current_config_id=None)
    summary_b = rec_b["summary_text"]
    
    assert "$0.0250" in summary_b or "0.025" in summary_b
    assert "p95_latency 640.0ms exceeds limit 500.0ms" in summary_b
    assert rec_b["cost_savings_vs_current_pct"] is None
    assert "cheaper than the current configuration" not in summary_b
