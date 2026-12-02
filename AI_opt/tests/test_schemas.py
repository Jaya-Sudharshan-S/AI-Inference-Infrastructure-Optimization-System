import json
from pathlib import Path
import jsonschema

SCHEMA_FILES = [
    "workload_spec.schema.json",
    "requirement_spec.schema.json",
    "candidate_config.schema.json",
    "benchmark_result.schema.json",
    "cost_record.schema.json",
    "evaluation_result.schema.json",
    "recommendation.schema.json",
    "baseline_run.schema.json",
    "comparison_report.schema.json",
]

def test_all_schemas_exist_and_are_valid_json():
    schemas_dir = Path(__file__).parent.parent / "schemas"
    assert schemas_dir.exists() and schemas_dir.is_dir()
    
    # Store schema resolver context
    store = {}
    for filename in SCHEMA_FILES:
        filepath = schemas_dir / filename
        assert filepath.exists(), f"Missing schema file: {filename}"
        with open(filepath, "r", encoding="utf-8") as f:
            schema_data = json.load(f)
            # Check draft-07 meta-schema validation
            jsonschema.Draft7Validator.check_schema(schema_data)
            store[filename] = schema_data
            
    assert len(store) == 9
