import json
from pathlib import Path
import jsonschema

MODEL_REPO = {
    "none": "Qwen/Qwen2.5-1.5B-Instruct",
    "awq": "Qwen/Qwen2.5-1.5B-Instruct-AWQ",
    "int8": "Qwen/Qwen2.5-1.5B-Instruct",
}

QUANTIZATIONS = ["none", "awq", "int8"]
INSTANCE_TYPES = ["g4dn.xlarge", "g5.xlarge"]
REPLICAS = [1, 2]
MAX_NUM_SEQS_DEFAULT = 128
MAX_NUM_SEQS_VARIANTS = [64, 256]
MAX_CONCURRENT_DEFAULT = 64
MAX_CONCURRENT_VARIANTS = [32, 128]

_SCHEMA_PATH = Path(__file__).parent.parent / "schemas" / "candidate_config.schema.json"

def _validate_candidate_config(config: dict) -> None:
    if _SCHEMA_PATH.exists():
        with open(_SCHEMA_PATH, "r", encoding="utf-8") as f:
            schema = json.load(f)
        jsonschema.validate(instance=config, schema=schema)

def generate_configs(workload: dict) -> list[dict]:
    configs = []
    # Step 1 — base grid: full cross product of quantization x instance_type x replicas
    for q in QUANTIZATIONS:
        for inst in INSTANCE_TYPES:
            for r in REPLICAS:
                c = {
                    "config_id": f"{q}-{inst}-r{r}-base",
                    "model": MODEL_REPO[q],
                    "quantization": q,
                    "instance_type": inst,
                    "gpu_count": 1,
                    "replicas": r,
                    "max_num_seqs": MAX_NUM_SEQS_DEFAULT,
                    "max_concurrent_requests": MAX_CONCURRENT_DEFAULT,
                }
                _validate_candidate_config(c)
                configs.append(c)
                
    # Step 2 — batching-parameter variation, applied to each quantization on g5.xlarge/replicas=1 only
    for q in QUANTIZATIONS:
        for seqs in MAX_NUM_SEQS_VARIANTS:
            c = {
                "config_id": f"{q}-g5.xlarge-r1-seq{seqs}-concdefault",
                "model": MODEL_REPO[q],
                "quantization": q,
                "instance_type": "g5.xlarge",
                "gpu_count": 1,
                "replicas": 1,
                "max_num_seqs": seqs,
                "max_concurrent_requests": MAX_CONCURRENT_DEFAULT,
            }
            _validate_candidate_config(c)
            configs.append(c)
            
        for conc in MAX_CONCURRENT_VARIANTS:
            c = {
                "config_id": f"{q}-g5.xlarge-r1-seqdefault-conc{conc}",
                "model": MODEL_REPO[q],
                "quantization": q,
                "instance_type": "g5.xlarge",
                "gpu_count": 1,
                "replicas": 1,
                "max_num_seqs": MAX_NUM_SEQS_DEFAULT,
                "max_concurrent_requests": conc,
            }
            _validate_candidate_config(c)
            configs.append(c)
            
    return configs
