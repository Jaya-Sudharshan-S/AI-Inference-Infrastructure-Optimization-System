def optimize(evaluations: list[dict]) -> dict:
    valid_evals = [e for e in evaluations if e.get("valid") is True]
    
    if not valid_evals:
        return {
            "recommended_config_id": None,
            "pareto_set": []
        }
        
    # Sort ascending by measured cost per 1k requests
    sorted_valid = sorted(valid_evals, key=lambda x: x["measured_cost_per_1k_requests_usd"])
    recommended_config_id = sorted_valid[0]["config_id"]
    
    # Pareto set calculation (cost vs p95 latency)
    # A config A dominates B if Cost(A) <= Cost(B) and Latency(A) <= Latency(B) with at least one strict inequality
    pareto_set = []
    for cand in valid_evals:
        cand_cost = cand["measured_cost_per_1k_requests_usd"]
        cand_lat = cand["measured_p95_latency_ms"]
        
        is_dominated = False
        for other in valid_evals:
            if other["config_id"] == cand["config_id"]:
                continue
            other_cost = other["measured_cost_per_1k_requests_usd"]
            other_lat = other["measured_p95_latency_ms"]
            
            if (other_cost <= cand_cost and other_lat <= cand_lat) and (other_cost < cand_cost or other_lat < cand_lat):
                is_dominated = True
                break
                
        if not is_dominated:
            pareto_set.append(cand["config_id"])
            
    return {
        "recommended_config_id": recommended_config_id,
        "pareto_set": pareto_set
    }
