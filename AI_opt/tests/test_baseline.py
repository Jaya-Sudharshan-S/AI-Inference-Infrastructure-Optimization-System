import os
import sys
import pytest
import datetime
import importlib.util
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "benchmark-store"))
import store as _store_module

_logger_path = Path(__file__).parent.parent / "baseline" / "logger.py"
_logger_spec = importlib.util.spec_from_file_location("logger", _logger_path)
_logger_module = importlib.util.module_from_spec(_logger_spec)
_logger_spec.loader.exec_module(_logger_module)

BaselineLogger = _logger_module.BaselineLogger

def test_baseline_run_rejection_rules():
    os.environ["MOCK_STORE"] = "true"
    
    logger = BaselineLogger()
    logger.start_run("req-001")
    
    # 1. Reject if configs_benchmarked is empty
    with pytest.raises(ValueError, match="configs_benchmarked cannot be empty"):
        logger.finish_run(final_config_id=None)
        
    # 2. Reject if final_config_id is set but has no matching benchmark result in store
    logger.log_config_benchmarked("cfg-non-existent")
    with pytest.raises(ValueError, match="no matching benchmark result in store"):
        logger.finish_run(final_config_id="cfg-non-existent")

def test_baseline_run_valid_session():
    os.environ["MOCK_STORE"] = "true"
    
    # Store a benchmark result first
    sample_bench = {
        "config_id": "cfg-manual-1",
        "run_id": "canonical",
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "warm_up_requests_excluded": 100,
        "measured_requests": 200,
        "latency_ms": {"p50": 100.0, "p95": 150.0, "p99": 200.0, "mean": 110.0},
        "time_to_first_token_ms": {"p50": 30.0, "p95": 50.0},
        "throughput_rps": 20.0,
        "tokens_per_sec": 1200.0,
        "gpu_utilization_pct": 75.0,
        "gpu_memory_used_gb": 6.0,
        "error_rate": 0.0,
        "model_load_time_excluded": True,
        "status": "completed",
        "engine": "vllm",
        "engine_version": "0.11.0",
        "region": "us-east-1"
    }
    _store_module.store_result(sample_bench, canonical=True)
    
    logger = BaselineLogger()
    logger.start_run("req-001")
    logger.log_config_considered("cfg-manual-1")
    logger.log_config_benchmarked("cfg-manual-1")
    logger.log_step("Checked p95 SLA latency", "sla_check")
    
    record = logger.finish_run(final_config_id="cfg-manual-1", notes="Manual choice based on SLA pass")
    
    assert record["requirement_id"] == "req-001"
    assert record["time_spent_seconds"] > 0
    assert "cfg-manual-1" in record["configs_benchmarked"]
    assert record["final_config_id"] == "cfg-manual-1"
    assert record["final_config_valid"] is True
    
    # Verify read-back from store
    fetched = _store_module.get_baseline_run("req-001")
    assert fetched is not None
    assert fetched["final_config_id"] == "cfg-manual-1"
