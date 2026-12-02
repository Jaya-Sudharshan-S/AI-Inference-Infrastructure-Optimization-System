MODEL_PARAMS = 1.5e9
BYTES_PER_PARAM = {"none": 2.0, "int8": 1.0, "awq": 0.6}
KV_CACHE_AND_ACTIVATION_RESERVE_GB = 2.0
INSTANCE_GPU_MEMORY_GB = {"g4dn.xlarge": 16, "g5.xlarge": 24}
HEADROOM_FACTOR = 0.85

def fits(config: dict) -> bool:
    model_gb = MODEL_PARAMS * BYTES_PER_PARAM[config["quantization"]] / 1e9
    required_gb = model_gb + KV_CACHE_AND_ACTIVATION_RESERVE_GB
    budget_gb = INSTANCE_GPU_MEMORY_GB.get(config["instance_type"], 16) * HEADROOM_FACTOR
    return required_gb <= budget_gb

def filter_stage1(configs: list[dict]) -> tuple[list[dict], list[dict]]:
    passed = []
    rejections = []
    
    for config in configs:
        cid = config.get("config_id", "unknown")
        
        # 1. Architecture check (AWQ/INT8 require Turing+; g4dn/g5 are both Turing+)
        # Note: If an instance type was non-Turing, we would reject here.
        
        # 2. GPU memory check
        if not fits(config):
            model_gb = MODEL_PARAMS * BYTES_PER_PARAM[config["quantization"]] / 1e9
            required_gb = model_gb + KV_CACHE_AND_ACTIVATION_RESERVE_GB
            budget_gb = INSTANCE_GPU_MEMORY_GB.get(config["instance_type"], 16) * HEADROOM_FACTOR
            reason = f"Model memory requirement ({required_gb:.2f} GB) exceeds GPU budget ({budget_gb:.2f} GB) on {config['instance_type']}"
            rejections.append({"config_id": cid, "reason": reason})
        else:
            passed.append(config)
            
    return passed, rejections
