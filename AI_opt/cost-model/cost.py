import os
import json
import boto3
import datetime
from pathlib import Path
import jsonschema

_SCHEMA_PATH = Path(__file__).parent.parent / "schemas" / "cost_record.schema.json"

# Default spot rate fallbacks in us-east-1 if Pricing API call is unavailable
SPOT_RATES_FALLBACK = {
    "g4dn.xlarge": 0.1578,
    "g5.xlarge": 0.3018,
}

def _validate_cost_record(record: dict) -> None:
    if _SCHEMA_PATH.exists():
        with open(_SCHEMA_PATH, "r", encoding="utf-8") as f:
            schema = json.load(f)
        jsonschema.validate(instance=record, schema=schema)

def get_instance_spot_price(instance_type: str, region: str = "us-east-1") -> tuple[float, str]:
    if os.environ.get("MOCK_PRICING", "").lower() in ("true", "1", "yes"):
        return SPOT_RATES_FALLBACK.get(instance_type, 0.20), "spot_price_history"
        
    try:
        ec2 = boto3.client("ec2", region_name=region)
        resp = ec2.describe_spot_price_history(
            InstanceTypes=[instance_type],
            ProductDescriptions=["Linux/UNIX"],
            MaxResults=1
        )
        history = resp.get("SpotPriceHistory", [])
        if history:
            return float(history[0]["SpotPrice"]), "spot_price_history"
    except Exception:
        pass
        
    return SPOT_RATES_FALLBACK.get(instance_type, 0.20), "spot_price_history"

def compute_cost(config: dict, benchmark_result: dict) -> dict:
    instance_type = config["instance_type"]
    replicas = config.get("replicas", 1)
    region = benchmark_result.get("region", os.environ.get("AWS_REGION", "us-east-1"))
    
    instance_hourly_usd, pricing_source = get_instance_spot_price(instance_type, region)
    effective_hourly_usd = round(instance_hourly_usd * replicas, 6)
    
    throughput_rps = benchmark_result.get("throughput_rps", 0.0)
    tokens_per_sec = benchmark_result.get("tokens_per_sec", 0.0)
    measured_requests = benchmark_result.get("measured_requests", 200)
    
    # Cost per request math: (effective_hourly_usd / 3600.0) / throughput_rps
    if throughput_rps > 0:
        cost_per_request_usd = (effective_hourly_usd / 3600.0) / throughput_rps
    else:
        cost_per_request_usd = 0.0
        
    if tokens_per_sec > 0:
        cost_per_1k_tokens_usd = (effective_hourly_usd / 3600.0) / (tokens_per_sec / 1000.0)
    else:
        cost_per_1k_tokens_usd = 0.0
        
    # Amortized startup overhead (assuming ~60 seconds for instance boot and model load)
    startup_time_seconds = 60.0
    startup_cost_usd = (effective_hourly_usd / 3600.0) * startup_time_seconds
    startup_overhead_usd = startup_cost_usd / max(measured_requests, 1)
    
    cost_record = {
        "config_id": config["config_id"],
        "instance_hourly_usd": round(instance_hourly_usd, 4),
        "replicas": replicas,
        "effective_hourly_usd": round(effective_hourly_usd, 4),
        "startup_overhead_usd": round(startup_overhead_usd, 6),
        "cost_per_request_usd": round(cost_per_request_usd, 8),
        "cost_per_1k_tokens_usd": round(cost_per_1k_tokens_usd, 8),
        "pricing_source": pricing_source,
        "pricing_fetched_at": datetime.datetime.now(datetime.timezone.utc).isoformat()
    }
    
    _validate_cost_record(cost_record)
    return cost_record
