import importlib.util
from pathlib import Path

_gen_path = Path(__file__).parent.parent / "config-generator" / "generate.py"
_gen_spec = importlib.util.spec_from_file_location("generate", _gen_path)
_gen_module = importlib.util.module_from_spec(_gen_spec)
_gen_spec.loader.exec_module(_gen_module)

_filter_path = Path(__file__).parent.parent / "config-generator" / "filter_stage1.py"
_filter_spec = importlib.util.spec_from_file_location("filter_stage1", _filter_path)
_filter_module = importlib.util.module_from_spec(_filter_spec)
_filter_spec.loader.exec_module(_filter_module)

generate_configs = _gen_module.generate_configs
filter_stage1 = _filter_module.filter_stage1

def test_filter_stage1_acceptance():
    sample_workload = {
        "workload_id": "wl-001",
        "model": "Qwen/Qwen2.5-1.5B-Instruct",
        "task_type": "chat",
        "request_rate_rps": 10,
        "concurrency": 50,
        "input_tokens": {"p50": 128, "p95": 512},
        "output_tokens": {"p50": 64, "p95": 256},
        "traffic_pattern": "steady",
        "dataset_name": "sharegpt",
        "random_seed": 42
    }
    
    raw_configs = generate_configs(sample_workload)
    passed, rejections = filter_stage1(raw_configs)
    
    assert len(passed) + len(rejections) == len(raw_configs)
    assert len(rejections) == len(raw_configs) - len(passed)
    
    # Also test with a synthetic config that violates GPU memory constraints
    synthetic_oversized_config = {
        "config_id": "synthetic-oversized",
        "model": "Qwen/Qwen2.5-1.5B-Instruct",
        "quantization": "none",
        "instance_type": "g4dn.xlarge", # 16GB * 0.85 = 13.6GB budget
        "gpu_count": 1,
        "replicas": 1,
        "max_num_seqs": 128,
        "max_concurrent_requests": 64
    }
    # Override MODEL_PARAMS temporarily to force an overflow
    _filter_module.MODEL_PARAMS = 100e9 # 100B params
    p, r = filter_stage1([synthetic_oversized_config])
    assert len(p) == 0
    assert len(r) == 1
    assert r[0]["config_id"] == "synthetic-oversized"
    assert "exceeds GPU budget" in r[0]["reason"]
    
    # Restore MODEL_PARAMS
    _filter_module.MODEL_PARAMS = 1.5e9
