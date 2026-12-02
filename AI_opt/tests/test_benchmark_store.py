import os
import pytest
import datetime
import importlib.util
from pathlib import Path

_store_path = Path(__file__).parent.parent / "benchmark-store" / "store.py"
_store_spec = importlib.util.spec_from_file_location("store", _store_path)
_store_module = importlib.util.module_from_spec(_store_spec)
_store_spec.loader.exec_module(_store_module)

store_result = _store_module.store_result
get_result = _store_module.get_result

def test_store_result_rejection_on_missing_required_fields():
    os.environ["MOCK_STORE"] = "true"
    
    valid_record = {
        "config_id": "test-config-1",
        "run_id": "test-run-1",
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "warm_up_requests_excluded": 100,
        "measured_requests": 200,
        "latency_ms": {"p50": 100.0, "p95": 200.0, "p99": 300.0, "mean": 150.0},
        "time_to_first_token_ms": {"p50": 40.0, "p95": 80.0},
        "throughput_rps": 25.0,
        "tokens_per_sec": 1600.0,
        "gpu_utilization_pct": 80.0,
        "gpu_memory_used_gb": 8.0,
        "error_rate": 0.0,
        "model_load_time_excluded": True,
        "status": "completed",
        "engine": "vllm",
        "engine_version": "0.11.0",
        "region": "us-east-1"
    }
    
    # 1. Missing warm_up_requests_excluded -> MUST raise ValueError
    invalid_1 = dict(valid_record)
    del invalid_1["warm_up_requests_excluded"]
    with pytest.raises(ValueError):
        store_result(invalid_1)
    assert get_result("test-config-1", "test-run-1") is None
    
    # 2. Missing model_load_time_excluded -> MUST raise ValueError
    invalid_2 = dict(valid_record)
    del invalid_2["model_load_time_excluded"]
    with pytest.raises(ValueError):
        store_result(invalid_2)
    assert get_result("test-config-1", "test-run-1") is None
    
    # 3. Valid record write & read-back
    store_result(valid_record, canonical=True)
    
    read_raw = get_result("test-config-1", "test-run-1")
    read_canonical = get_result("test-config-1", "canonical")
    
    assert read_raw == valid_record
    assert read_canonical["config_id"] == valid_record["config_id"]
    assert read_canonical["run_id"] == "canonical"
