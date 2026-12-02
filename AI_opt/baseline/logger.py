import os
import sys
import uuid
import time
import json
import argparse
import datetime
import importlib.util
from pathlib import Path
import jsonschema

store_dir = str(Path(__file__).parent.parent / "benchmark-store")
if store_dir not in sys.path:
    sys.path.insert(0, store_dir)
import store as _store_module

_SCHEMA_PATH = Path(__file__).parent.parent / "schemas" / "baseline_run.schema.json"

class BaselineLogger:
    def __init__(self, protocol_version: str = "1.0.0"):
        self.protocol_version = protocol_version
        self.baseline_run_id = None
        self.requirement_id = None
        self.start_time = None
        self.end_time = None
        self.configs_considered = []
        self.configs_benchmarked = []
        self.manual_steps_log = []

    def start_run(self, requirement_id: str) -> None:
        self.baseline_run_id = f"base-{uuid.uuid4().hex[:8]}"
        self.requirement_id = requirement_id
        self.start_time = datetime.datetime.now(datetime.timezone.utc)
        self.configs_considered = []
        self.configs_benchmarked = []
        self.manual_steps_log = []
        self.log_step(f"Started baseline run session for requirement {requirement_id}", "selection")

    def log_step(self, description: str, step_type: str) -> None:
        valid_types = ["selection", "benchmark_run", "cost_calc", "sla_check", "decision"]
        if step_type not in valid_types:
            raise ValueError(f"Invalid step_type '{step_type}'. Must be one of {valid_types}")
            
        step = {
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "step_description": description,
            "step_type": step_type
        }
        self.manual_steps_log.append(step)

    def log_config_considered(self, config_id: str) -> None:
        if config_id not in self.configs_considered:
            self.configs_considered.append(config_id)
        self.log_step(f"Considered candidate config: {config_id}", "selection")

    def log_config_benchmarked(self, config_id: str) -> None:
        if config_id not in self.configs_considered:
            self.configs_considered.append(config_id)
        if config_id not in self.configs_benchmarked:
            self.configs_benchmarked.append(config_id)
        self.log_step(f"Executed benchmark run for config: {config_id}", "benchmark_run")

    def finish_run(self, final_config_id: str | None, notes: str | None = None) -> dict:
        if not self.start_time:
            raise RuntimeError("Run was not started. Call start_run() first.")
            
        self.end_time = datetime.datetime.now(datetime.timezone.utc)
        duration_seconds = (self.end_time - self.start_time).total_seconds()
        time_spent = max(round(duration_seconds, 2), 0.01)
            
        if not self.configs_benchmarked:
            raise ValueError("baseline_run rejected: configs_benchmarked cannot be empty!")
            
        final_config_valid = False
        if final_config_id is not None:
            # Check if matching benchmark result exists in Component 4 store
            res = _store_module.get_result(final_config_id)
            if not res:
                raise ValueError(f"baseline_run rejected: final_config_id '{final_config_id}' has no matching benchmark result in store!")
            
            # Simple validity check based on benchmark result status & errors
            final_config_valid = (res.get("status") == "completed")
            
        self.log_step(f"Finished baseline run session. Chosen config: {final_config_id}", "decision")
        
        record = {
            "baseline_run_id": self.baseline_run_id,
            "requirement_id": self.requirement_id,
            "protocol_version": self.protocol_version,
            "started_at": self.start_time.isoformat(),
            "ended_at": self.end_time.isoformat(),
            "time_spent_seconds": time_spent,
            "configs_considered": self.configs_considered,
            "configs_benchmarked": self.configs_benchmarked,
            "manual_steps_log": self.manual_steps_log,
            "final_config_id": final_config_id,
            "final_config_valid": final_config_valid,
            "notes": notes
        }
        
        if _SCHEMA_PATH.exists():
            with open(_SCHEMA_PATH, "r", encoding="utf-8") as f:
                schema = json.load(f)
            jsonschema.validate(instance=record, schema=schema)
            
        _store_module.store_baseline_run(record)
        return record

def main():
    parser = argparse.ArgumentParser(description="Interactive Baseline Optimization Logger")
    parser.add_argument("--requirement-id", required=True, help="Requirement ID for the baseline run")
    args = parser.parse_args()
    
    logger = BaselineLogger()
    logger.start_run(args.requirement_id)
    print(f"Started interactive baseline logger session for requirement {args.requirement_id}")
    
    while True:
        print("\n--- Baseline Menu ---")
        print("1. Log Step")
        print("2. Log Config Considered")
        print("3. Log Config Benchmarked")
        print("4. Finish Run")
        choice = input("Select option (1-4): ").strip()
        
        if choice == "1":
            desc = input("Step description: ").strip()
            stype = input("Step type (selection/benchmark_run/cost_calc/sla_check/decision): ").strip()
            logger.log_step(desc, stype)
        elif choice == "2":
            cid = input("Config ID considered: ").strip()
            logger.log_config_considered(cid)
        elif choice == "3":
            cid = input("Config ID benchmarked: ").strip()
            logger.log_config_benchmarked(cid)
        elif choice == "4":
            fcid = input("Final chosen config ID (or enter for none): ").strip() or None
            notes = input("Session notes: ").strip() or None
            rec = logger.finish_run(fcid, notes)
            print(f"\nBaseline run completed successfully! Baseline Run ID: {rec['baseline_run_id']}")
            break

if __name__ == "__main__":
    main()
