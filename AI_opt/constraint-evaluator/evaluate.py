import json
from pathlib import Path
import jsonschema

_SCHEMA_PATH = Path(__file__).parent.parent / "schemas" / "evaluation_result.schema.json"

def _validate_evaluation_result(result: dict) -> None:
    if _SCHEMA_PATH.exists():
        with open(_SCHEMA_PATH, "r", encoding="utf-8") as f:
            schema = json.load(f)
        jsonschema.validate(instance=result, schema=schema)

def evaluate(requirement: dict, benchmark_result: dict, cost_record: dict) -> dict:
    violations = []
    
    status = benchmark_result.get("status", "completed")
    if status != "completed":
        violations.append(f"benchmark status '{status}' is not completed")
        
    measured_p95 = benchmark_result.get("latency_ms", {}).get("p95", 0.0)
    measured_p99 = benchmark_result.get("latency_ms", {}).get("p99", 0.0)
    measured_throughput = benchmark_result.get("throughput_rps", 0.0)
    cost_per_req = cost_record.get("cost_per_request_usd", 0.0)
    measured_cost_1k = cost_per_req * 1000.0
    
    # 1. p95 latency check
    max_p95 = requirement.get("max_p95_latency_ms")
    if max_p95 is not None and measured_p95 > max_p95:
        violations.append(f"p95_latency {measured_p95:.1f}ms exceeds limit {max_p95:.1f}ms")
        
    # 2. p99 latency check
    max_p99 = requirement.get("max_p99_latency_ms")
    if max_p99 is not None and measured_p99 > max_p99:
        violations.append(f"p99_latency {measured_p99:.1f}ms exceeds limit {max_p99:.1f}ms")
        
    # 3. min throughput check
    min_throughput = requirement.get("min_throughput_rps")
    if min_throughput is not None and measured_throughput < min_throughput:
        violations.append(f"throughput {measured_throughput:.1f} req/s below limit {min_throughput:.1f} req/s")
        
    # 4. max cost check
    max_cost_1k = requirement.get("max_cost_per_1k_requests_usd")
    if max_cost_1k is not None and measured_cost_1k > max_cost_1k:
        violations.append(f"cost_per_1k_requests ${measured_cost_1k:.4f} exceeds limit ${max_cost_1k:.4f}")
        
    is_valid = len(violations) == 0
    
    eval_result = {
        "config_id": benchmark_result["config_id"],
        "requirement_id": requirement["requirement_id"],
        "valid": is_valid,
        "violations": violations,
        "measured_p95_latency_ms": round(measured_p95, 2),
        "measured_throughput_rps": round(measured_throughput, 2),
        "measured_cost_per_1k_requests_usd": round(measured_cost_1k, 6)
    }
    
    _validate_evaluation_result(eval_result)
    return eval_result
