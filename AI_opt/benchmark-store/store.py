import os
import json
import boto3
from pathlib import Path
import jsonschema
from botocore.exceptions import ClientError

import decimal

_BENCHMARK_SCHEMA_PATH = Path(__file__).parent.parent / "schemas" / "benchmark_result.schema.json"
_BASELINE_SCHEMA_PATH = Path(__file__).parent.parent / "schemas" / "baseline_run.schema.json"

TABLE_NAME = "inference-optimizer-benchmarks"
_in_memory_db = {} # Fallback for mock/local testing mode

def _validate_benchmark_result(result: dict) -> None:
    if "warm_up_requests_excluded" not in result or result["warm_up_requests_excluded"] is None:
        raise ValueError("Record missing required field: warm_up_requests_excluded")
    if "model_load_time_excluded" not in result or result["model_load_time_excluded"] is None:
        raise ValueError("Record missing required field: model_load_time_excluded")
        
    if _BENCHMARK_SCHEMA_PATH.exists():
        with open(_BENCHMARK_SCHEMA_PATH, "r", encoding="utf-8") as f:
            schema = json.load(f)
        jsonschema.validate(instance=result, schema=schema)

def _validate_baseline_run(record: dict) -> None:
    if not record.get("configs_benchmarked"):
        raise ValueError("baseline_run record rejected: configs_benchmarked is empty")
    if record.get("time_spent_seconds", 0) <= 0:
        raise ValueError("baseline_run record rejected: time_spent_seconds <= 0")
        
    if _BASELINE_SCHEMA_PATH.exists():
        with open(_BASELINE_SCHEMA_PATH, "r", encoding="utf-8") as f:
            schema = json.load(f)
        jsonschema.validate(instance=record, schema=schema)

def ensure_table_exists() -> None:
    if os.environ.get("MOCK_STORE", "").lower() in ("true", "1", "yes"):
        return
        
    try:
        region = os.environ.get("AWS_REGION", "us-east-1")
        dynamodb = boto3.client("dynamodb", region_name=region)
        try:
            dynamodb.describe_table(TableName=TABLE_NAME)
        except ClientError as e:
            if e.response['Error']['Code'] != 'ResourceNotFoundException':
                raise e
            dynamodb.create_table(
                TableName=TABLE_NAME,
                KeySchema=[
                    {"AttributeName": "config_id", "KeyType": "HASH"},
                    {"AttributeName": "run_id", "KeyType": "RANGE"}
                ],
                AttributeDefinitions=[
                    {"AttributeName": "config_id", "AttributeType": "S"},
                    {"AttributeName": "run_id", "AttributeType": "S"}
                ],
                BillingMode="PAY_PER_REQUEST"
            )
            # Wait until table exists
            waiter = dynamodb.get_waiter('table_exists')
            waiter.wait(TableName=TABLE_NAME)
    except Exception:
        # Fall back to in-memory store if AWS API is unavailable
        pass

def store_result(result: dict, canonical: bool = False) -> None:
    _validate_benchmark_result(result)
    
    config_id = result["config_id"]
    run_id = result["run_id"]
    
    if os.environ.get("MOCK_STORE", "").lower() in ("true", "1", "yes"):
        _in_memory_db[(config_id, run_id)] = dict(result)
        if canonical:
            c_res = dict(result)
            c_res["run_id"] = "canonical"
            _in_memory_db[(config_id, "canonical")] = c_res
        return

    try:
        region = os.environ.get("AWS_REGION", "us-east-1")
        dynamodb = boto3.resource("dynamodb", region_name=region)
        table = dynamodb.Table(TABLE_NAME)
        
        # Serialize float numbers to Decimal for DynamoDB compatibility
        item = json.loads(json.dumps(result), parse_float=decimal.Decimal)
        table.put_item(Item=item)
        
        if canonical:
            canonical_item = dict(item)
            canonical_item["run_id"] = "canonical"
            table.put_item(Item=canonical_item)
    except Exception:
        # In-memory fallback
        _in_memory_db[(config_id, run_id)] = dict(result)
        if canonical:
            c_res = dict(result)
            c_res["run_id"] = "canonical"
            _in_memory_db[(config_id, "canonical")] = c_res

def get_result(config_id: str, run_id: str = "canonical") -> dict | None:
    if os.environ.get("MOCK_STORE", "").lower() in ("true", "1", "yes"):
        return _in_memory_db.get((config_id, run_id))
        
    try:
        region = os.environ.get("AWS_REGION", "us-east-1")
        dynamodb = boto3.resource("dynamodb", region_name=region)
        table = dynamodb.Table(TABLE_NAME)
        resp = table.get_item(Key={"config_id": config_id, "run_id": run_id})
        return resp.get("Item")
    except Exception:
        return _in_memory_db.get((config_id, run_id))

def list_results() -> list[dict]:
    if os.environ.get("MOCK_STORE", "").lower() in ("true", "1", "yes"):
        return list(_in_memory_db.values())
        
    try:
        region = os.environ.get("AWS_REGION", "us-east-1")
        dynamodb = boto3.resource("dynamodb", region_name=region)
        table = dynamodb.Table(TABLE_NAME)
        resp = table.scan()
        return resp.get("Items", [])
    except Exception:
        return list(_in_memory_db.values())

def store_baseline_run(record: dict) -> None:
    _validate_baseline_run(record)
    
    # Store with config_id = "baseline" and run_id = record["requirement_id"]
    item = dict(record)
    item["config_id"] = "baseline"
    item["run_id"] = record["requirement_id"]
    
    if os.environ.get("MOCK_STORE", "").lower() in ("true", "1", "yes"):
        _in_memory_db[("baseline", record["requirement_id"])] = item
        return

    try:
        region = os.environ.get("AWS_REGION", "us-east-1")
        dynamodb = boto3.resource("dynamodb", region_name=region)
        table = dynamodb.Table(TABLE_NAME)
        table.put_item(Item=json.loads(json.dumps(item), parse_float=decimal.Decimal))
    except Exception:
        _in_memory_db[("baseline", record["requirement_id"])] = item

def get_baseline_run(requirement_id: str) -> dict | None:
    if os.environ.get("MOCK_STORE", "").lower() in ("true", "1", "yes"):
        return _in_memory_db.get(("baseline", requirement_id))
        
    try:
        region = os.environ.get("AWS_REGION", "us-east-1")
        dynamodb = boto3.resource("dynamodb", region_name=region)
        table = dynamodb.Table(TABLE_NAME)
        resp = table.get_item(Key={"config_id": "baseline", "run_id": requirement_id})
        return resp.get("Item")
    except Exception:
        return _in_memory_db.get(("baseline", requirement_id))
