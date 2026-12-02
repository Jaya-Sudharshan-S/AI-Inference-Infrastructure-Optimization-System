import os
import sys
import datetime
import importlib.util
from pathlib import Path

# Shared store setup
sys.path.insert(0, str(Path(__file__).parent.parent / "benchmark-store"))
import store as _store_module

_comp_path = Path(__file__).parent.parent / "comparison" / "compare.py"
_comp_spec = importlib.util.spec_from_file_location("compare", _comp_path)
_comp_module = importlib.util.module_from_spec(_comp_spec)
_comp_spec.loader.exec_module(_comp_module)

generate_comparison = _comp_module.generate_comparison

def test_comparison_report_acceptance():
    os.environ["MOCK_STORE"] = "true"
    
    # Pre-populate store with benchmark result for traditional final config
    trad_bench = {
        "config_id": "cfg-traditional",
        "run_id": "canonical",
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "warm_up_requests_excluded": 100,
        "measured_requests": 200,
        "latency_ms": {"p50": 300.0, "p95": 450.0, "p99": 600.0, "mean": 320.0},
        "time_to_first_token_ms": {"p50": 100.0, "p95": 180.0},
        "throughput_rps": 20.0,
        "tokens_per_sec": 1200.0,
        "gpu_utilization_pct": 80.0,
        "gpu_memory_used_gb": 8.0,
        "error_rate": 0.0,
        "model_load_time_excluded": True,
        "status": "completed",
        "engine": "vllm",
        "engine_version": "0.11.0",
        "region": "us-east-1"
    }
    _store_module.store_result(trad_bench, canonical=True)
    
    baseline_run = {
        "baseline_run_id": "base-100",
        "requirement_id": "req-001",
        "protocol_version": "1.0.0",
        "started_at": "2026-09-20T10:00:00Z",
        "ended_at": "2026-09-20T10:30:00Z",
        "time_spent_seconds": 1800.0, # 30 mins
        "configs_considered": ["cfg-traditional", "cfg-alt"],
        "configs_benchmarked": ["cfg-traditional"],
        "manual_steps_log": [
            {"timestamp": "2026-09-20T10:00:00Z", "step_description": "Selected config", "step_type": "selection"},
            {"timestamp": "2026-09-20T10:10:00Z", "step_description": "Ran benchmark", "step_type": "benchmark_run"},
            {"timestamp": "2026-09-20T10:20:00Z", "step_description": "Calculated cost", "step_type": "cost_calc"},
            {"timestamp": "2026-09-20T10:25:00Z", "step_description": "Checked SLA", "step_type": "sla_check"},
            {"timestamp": "2026-09-20T10:30:00Z", "step_description": "Made decision", "step_type": "decision"}
        ], # 5 steps
        "final_config_id": "cfg-traditional",
        "final_config_valid": True,
        "notes": "Hand-picked traditional config"
    }
    
    system_evaluations = [
        {
            "config_id": "cfg-traditional",
            "requirement_id": "req-001",
            "valid": True,
            "violations": [],
            "measured_p95_latency_ms": 450.0,
            "measured_throughput_rps": 20.0,
            "measured_cost_per_1k_requests_usd": 0.0500 # $0.05 / 1k req
        },
        {
            "config_id": "cfg-system-opt",
            "requirement_id": "req-001",
            "valid": True,
            "violations": [],
            "measured_p95_latency_ms": 320.0,
            "measured_throughput_rps": 35.0,
            "measured_cost_per_1k_requests_usd": 0.0200 # $0.02 / 1k req
        }
    ]
    
    recommendation = {
        "requirement_id": "req-001",
        "recommended_config_id": "cfg-system-opt",
        "recommended_config_cost_usd_per_1k_req": 0.0200,
        "evaluated_configs": system_evaluations,
        "rejected_configs": [],
        "pareto_set": ["cfg-system-opt"],
        "current_config_id": "cfg-traditional",
        "current_config_evaluation": system_evaluations[0],
        "cost_savings_vs_current_pct": 60.0,
        "summary_text": "Configuration cfg-system-opt satisfies requirements."
    }
    
    sys_total_time = 300.0 # 5 mins
    sys_gpu_hours = 0.5
    
    report = generate_comparison(
        baseline_run=baseline_run,
        system_evaluations=system_evaluations,
        recommendation=recommendation,
        system_run_id="sys-run-100",
        system_total_time_seconds=sys_total_time,
        system_gpu_hours=sys_gpu_hours
    )
    
    # Pre-computed Expected Calculations:
    # 1. Traditional cost: $0.0500, System cost: $0.0200 -> Cost diff: (0.05 - 0.02) / 0.05 * 100 = 60.0%
    # 2. Traditional time: 1800s, System time: 300s -> Time red: (1800 - 300) / 1800 * 100 = 83.33%
    # 3. Traditional steps: 5, System steps: 0 -> Effort red: (5 - 0) / 5 * 100 = 100.0%
    # 4. Best known valid cost: 0.0200 (cfg-system-opt). Quality above best: (0.02 - 0.02) / 0.02 * 100 = 0.0%
    
    expected_cost_diff = 60.0
    expected_time_red = 83.33
    expected_effort_red = 100.0
    expected_quality_above_best = 0.0
    
    assert abs(report["cost_difference_pct"] - expected_cost_diff) < 1e-2
    assert abs(report["optimization_time_reduction_pct"] - expected_time_red) < 1e-2
    assert abs(report["human_effort_reduction_pct"] - expected_effort_red) < 1e-2
    assert abs(report["optimization_quality_pct_above_best_known"] - expected_quality_above_best) < 1e-2
    
    table = report["summary_table_text"]
    assert "TRADITIONAL" in table
    assert "OUR SYSTEM" in table
    assert "30.0 min" in table # 1800s / 60
    assert "5.0 min" in table  # 300s / 60
    assert "$0.0500/1k req" in table
    assert "$0.0200/1k req" in table
    assert "60.0%" in table
    assert "83.3% reduction" in table
    assert "100.0% reduction" in table
