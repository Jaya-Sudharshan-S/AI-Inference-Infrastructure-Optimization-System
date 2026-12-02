import importlib.util
from pathlib import Path

# Load config-generator/generate.py dynamically due to hyphenated directory name
_gen_path = Path(__file__).parent.parent / "config-generator" / "generate.py"
_spec = importlib.util.spec_from_file_location("generate", _gen_path)
_gen_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_gen_module)

generate_configs = _gen_module.generate_configs

def test_generate_configs_acceptance():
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
    
    configs = generate_configs(sample_workload)
    
    # 1. Total configs count must be exactly 24
    assert len(configs) == 24
    
    # 2. Each of the 5 varying fields must vary across the generated configs
    varying_fields = ["quantization", "instance_type", "replicas", "max_num_seqs", "max_concurrent_requests"]
    for field in varying_fields:
        unique_vals = set(c[field] for c in configs)
        assert len(unique_vals) > 1, f"Field {field} did not vary!"

    # 3. Unique config_ids
    config_ids = [c["config_id"] for c in configs]
    assert len(config_ids) == len(set(config_ids)), "Duplicate config_ids generated!"
