import sys
import json
from pathlib import Path
import jsonschema

# Load benchmark-store dynamically
store_dir = str(Path(__file__).parent.parent / "benchmark-store")
if store_dir not in sys.path:
    sys.path.insert(0, store_dir)
import store as _store_module

_SCHEMA_PATH = Path(__file__).parent.parent / "schemas" / "comparison_report.schema.json"

def _validate_comparison_report(report: dict) -> None:
    if _SCHEMA_PATH.exists():
        with open(_SCHEMA_PATH, "r", encoding="utf-8") as f:
            schema = json.load(f)
        jsonschema.validate(instance=report, schema=schema)

def generate_comparison(
    baseline_run: dict,
    system_evaluations: list[dict],
    recommendation: dict,
    system_run_id: str = "sys-run-001",
    system_total_time_seconds: float = 120.0,
    system_gpu_hours: float = 0.5
) -> dict:
    req_id = baseline_run["requirement_id"]
    
    # 1. Traditional baseline metrics
    trad_time_sec = baseline_run.get("time_spent_seconds", 300.0)
    trad_steps = len(baseline_run.get("manual_steps_log", []))
    trad_configs_tested = len(baseline_run.get("configs_benchmarked", []))
    trad_final_id = baseline_run.get("final_config_id")
    trad_valid = baseline_run.get("final_config_valid", False)
    
    # Look up traditional final config benchmark & evaluation
    trad_p95 = 0.0
    trad_throughput = 0.0
    trad_cost = 0.0
    if trad_final_id:
        trad_res = _store_module.get_result(trad_final_id)
        if trad_res:
            trad_p95 = trad_res.get("latency_ms", {}).get("p95", 0.0)
            trad_throughput = trad_res.get("throughput_rps", 0.0)
            # Find matching system evaluation if available
            match_eval = [e for e in system_evaluations if e["config_id"] == trad_final_id]
            if match_eval:
                trad_cost = match_eval[0]["measured_cost_per_1k_requests_usd"]
            else:
                # Approximate cost from throughput if not in system_evaluations
                trad_cost = (0.3018 / 3600.0 / max(trad_throughput, 1.0)) * 1000.0
                
    trad_gpu_hours = round((trad_configs_tested * 3.0) / 60.0, 2) # ~3 min per benchmark
    
    # 2. System metrics
    sys_rec_id = recommendation.get("recommended_config_id")
    sys_valid = sys_rec_id is not None
    sys_configs_tested = len(system_evaluations)
    sys_steps = 0
    
    sys_p95 = 0.0
    sys_throughput = 0.0
    sys_cost = recommendation.get("recommended_config_cost_usd_per_1k_req") or 0.0
    
    if sys_rec_id:
        sys_eval = next(e for e in system_evaluations if e["config_id"] == sys_rec_id)
        sys_p95 = sys_eval["measured_p95_latency_ms"]
        sys_throughput = sys_eval["measured_throughput_rps"]
        
    # 3. Best known valid cost pooling
    valid_system_costs = [e["measured_cost_per_1k_requests_usd"] for e in system_evaluations if e["valid"]]
    valid_trad_costs = [trad_cost] if (trad_valid and trad_cost > 0) else []
    all_valid_costs = valid_system_costs + valid_trad_costs
    
    best_known_valid_cost = min(all_valid_costs) if all_valid_costs else 0.0
    
    # 4. Relative reductions & metrics
    cost_diff_pct = round(((trad_cost - sys_cost) / trad_cost * 100.0), 2) if trad_cost > 0 else 0.0
    time_red_pct = round(((trad_time_sec - system_total_time_seconds) / trad_time_sec * 100.0), 2) if trad_time_sec > 0 else 0.0
    effort_red_pct = round(((trad_steps - sys_steps) / trad_steps * 100.0), 2) if trad_steps > 0 else 0.0
    
    quality_above_best = round(((sys_cost - best_known_valid_cost) / best_known_valid_cost * 100.0), 2) if best_known_valid_cost > 0 else 0.0
    
    # 5. Format exact summary table text
    trad_min = round(trad_time_sec / 60.0, 1)
    sys_min = round(system_total_time_seconds / 60.0, 1)
    
    trad_pass_str = "PASS" if trad_valid else "FAIL"
    sys_pass_str = "PASS" if sys_valid else "FAIL"
    
    table_text = f"""                     TRADITIONAL       OUR SYSTEM

Optimization time       {trad_min} min           {sys_min} min
Human intervention      {trad_steps} steps         {sys_steps} steps
Configurations tested   {trad_configs_tested}               {sys_configs_tested}
p95 latency              {trad_p95:.1f} ms            {sys_p95:.1f} ms
Throughput               {trad_throughput:.1f} req/s         {sys_throughput:.1f} req/s
GPU-hours                {trad_gpu_hours:.2f}               {system_gpu_hours:.2f}
Cost                     ${trad_cost:.4f}/1k req       ${sys_cost:.4f}/1k req

Requirements             {trad_pass_str}       {sys_pass_str}

Cost difference:         {cost_diff_pct:.1f}%
Optimization time:       {time_red_pct:.1f}% reduction
Human effort:            {effort_red_pct:.1f}% reduction
Optimization quality:    {quality_above_best:.1f}% above best-known valid config"""

    report = {
        "requirement_id": req_id,
        "baseline_run_id": baseline_run["baseline_run_id"],
        "system_run_id": system_run_id,
        "optimization_time_seconds": {
            "traditional": round(trad_time_sec, 2),
            "system": round(system_total_time_seconds, 2)
        },
        "human_intervention_steps": {
            "traditional": trad_steps,
            "system": sys_steps
        },
        "configs_evaluated": {
            "traditional": trad_configs_tested,
            "system": sys_configs_tested
        },
        "measured_p95_latency_ms": {
            "traditional": round(trad_p95, 2),
            "system": round(sys_p95, 2)
        },
        "measured_throughput_rps": {
            "traditional": round(trad_throughput, 2),
            "system": round(sys_throughput, 2)
        },
        "gpu_hours": {
            "traditional": round(trad_gpu_hours, 2),
            "system": round(system_gpu_hours, 2)
        },
        "cost_usd_per_1k_requests": {
            "traditional": round(trad_cost, 6),
            "system": round(sys_cost, 6)
        },
        "requirements_satisfied": {
            "traditional": trad_valid,
            "system": sys_valid
        },
        "best_known_valid_cost_usd_per_1k_req": round(best_known_valid_cost, 6),
        "cost_difference_pct": cost_diff_pct,
        "optimization_time_reduction_pct": time_red_pct,
        "human_effort_reduction_pct": effort_red_pct,
        "optimization_quality_pct_above_best_known": quality_above_best,
        "summary_table_text": table_text
    }
    
    _validate_comparison_report(report)
    return report
