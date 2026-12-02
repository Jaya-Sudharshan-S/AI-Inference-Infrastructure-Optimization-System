import json
from pathlib import Path
import jsonschema

_SCHEMA_PATH = Path(__file__).parent.parent / "schemas" / "recommendation.schema.json"

def _validate_recommendation(recommendation: dict) -> None:
    if _SCHEMA_PATH.exists():
        with open(_SCHEMA_PATH, "r", encoding="utf-8") as f:
            schema = json.load(f)
        resolver = jsonschema.RefResolver(base_uri=_SCHEMA_PATH.parent.as_uri() + "/", referrer=schema)
        jsonschema.validate(instance=recommendation, schema=schema, resolver=resolver)

def generate_recommendation(
    requirement: dict,
    evaluations: list[dict],
    optimizer_output: dict,
    current_config_id: str | None = None
) -> dict:
    recommended_id = optimizer_output.get("recommended_config_id")
    pareto_set = optimizer_output.get("pareto_set", [])
    requirement_id = requirement["requirement_id"]
    n_evaluated = len(evaluations)
    
    rejected_configs = []
    for e in evaluations:
        if not e["valid"]:
            reason = e["violations"][0] if e["violations"] else "Unknown constraint violation"
            rejected_configs.append({"config_id": e["config_id"], "reason": reason})
            
    if recommended_id is None:
        summary_text = (
            f"No configuration evaluated satisfied all requirements among {n_evaluated} candidates evaluated. "
            f"Please relax requirements or expand candidate options."
        )
        rec_payload = {
            "requirement_id": requirement_id,
            "recommended_config_id": None,
            "recommended_config_cost_usd_per_1k_req": None,
            "evaluated_configs": evaluations,
            "rejected_configs": rejected_configs,
            "pareto_set": pareto_set,
            "current_config_id": current_config_id,
            "current_config_evaluation": None,
            "cost_savings_vs_current_pct": None,
            "summary_text": summary_text
        }
        _validate_recommendation(rec_payload)
        return rec_payload
        
    rec_eval = next(e for e in evaluations if e["config_id"] == recommended_id)
    recommended_cost = rec_eval["measured_cost_per_1k_requests_usd"]
    
    # Identify cheaper rejected config Z (or any rejected config Z if none cheaper)
    cheaper_rejected = [e for e in evaluations if not e["valid"] and e["measured_cost_per_1k_requests_usd"] < recommended_cost]
    if cheaper_rejected:
        z_eval = cheaper_rejected[0]
        z_id = z_eval["config_id"]
        z_reason = z_eval["violations"][0] if z_eval["violations"] else "violates requirement"
        z_sentence = f"Configuration {z_id} is cheaper but violates requirement ({z_reason})."
    elif rejected_configs:
        z_eval = next(e for e in evaluations if not e["valid"])
        z_id = z_eval["config_id"]
        z_reason = z_eval["violations"][0] if z_eval["violations"] else "violates requirement"
        z_sentence = f"Configuration {z_id} violates requirement ({z_reason})."
    else:
        z_sentence = "All evaluated configurations satisfied the requirements."
        
    # Identify valid config W that costs more than X
    more_expensive_valid = [e for e in evaluations if e["valid"] and e["measured_cost_per_1k_requests_usd"] > recommended_cost]
    if more_expensive_valid:
        w_id = more_expensive_valid[0]["config_id"]
        w_sentence = f"Configuration {w_id} satisfies requirements but costs more than {recommended_id}."
    else:
        w_sentence = f"No higher-cost valid configurations were evaluated."
        
    base_summary = (
        f"Configuration {recommended_id} satisfies all requirements at measured cost ${recommended_cost:.4f}/1k requests. "
        f"{z_sentence} {w_sentence} "
        f"{recommended_id} is the lowest-cost valid configuration among {n_evaluated} evaluated."
    )
    
    current_eval = None
    cost_savings_pct = None
    
    if current_config_id is not None:
        matching_current = [e for e in evaluations if e["config_id"] == current_config_id]
        if not matching_current:
            raise ValueError(f"current_config_id '{current_config_id}' was specified but not found in benchmarked evaluations!")
        current_eval = matching_current[0]
        current_cost = current_eval["measured_cost_per_1k_requests_usd"]
        
        if current_cost > 0:
            cost_savings_pct = round(((current_cost - recommended_cost) / current_cost) * 100.0, 2)
            comp_sentence = f" This is {cost_savings_pct:.1f}% cheaper than the current configuration ({current_config_id}), which costs ${current_cost:.4f}/1k requests."
            base_summary += comp_sentence

    rec_payload = {
        "requirement_id": requirement_id,
        "recommended_config_id": recommended_id,
        "recommended_config_cost_usd_per_1k_req": round(recommended_cost, 6),
        "evaluated_configs": evaluations,
        "rejected_configs": rejected_configs,
        "pareto_set": pareto_set,
        "current_config_id": current_config_id,
        "current_config_evaluation": current_eval,
        "cost_savings_vs_current_pct": cost_savings_pct,
        "summary_text": base_summary
    }
    
    _validate_recommendation(rec_payload)
    return rec_payload
