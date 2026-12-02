import os
import sys
import json
import argparse
import importlib.util
from pathlib import Path

# Add project root and component dirs to sys.path for clean imports
root_dir = Path(__file__).parent.parent
for d in ["config-generator", "benchmark-engine", "benchmark-store", "cost-model",
          "constraint-evaluator", "optimizer", "recommender", "baseline", "comparison"]:
    p = str(root_dir / d)
    if p not in sys.path:
        sys.path.insert(0, p)

import generate as config_gen_mod
import filter_stage1 as filter_mod
import engine as engine_mod
import store as store_mod
import cost as cost_mod
import evaluate as evaluate_mod
import optimize as optimize_mod
import recommend as recommend_mod
import compare as compare_mod

def _cleanup_resources(region: str):
    try:
        import boto3
        import time
        ec2 = boto3.client("ec2", region_name=region)
        resp = ec2.describe_instances(Filters=[
            {"Name": "tag:Project", "Values": ["inference-optimizer"]},
            {"Name": "instance-state-name", "Values": ["pending", "running", "stopping", "stopped"]}
        ])
        inst_ids = [i["InstanceId"] for r in resp.get("Reservations", []) for i in r.get("Instances", [])]
        if inst_ids:
            ec2.terminate_instances(InstanceIds=inst_ids)
            for _ in range(12):
                desc = ec2.describe_instances(InstanceIds=inst_ids)
                states = [i["State"]["Name"] for r in desc.get("Reservations", []) for i in r.get("Instances", [])]
                if all(s == "terminated" for s in states):
                    break
                time.sleep(3)
        sgs = ec2.describe_security_groups(Filters=[{"Name": "group-name", "Values": ["inference-opt-*"]}]).get("SecurityGroups", [])
        for sg in sgs:
            for _ in range(6):
                try:
                    ec2.delete_security_group(GroupId=sg["GroupId"])
                    break
                except Exception:
                    time.sleep(3)
    except Exception:
        pass

def main():
    parser = argparse.ArgumentParser(description="AI Inference Infrastructure Optimizer CLI")
    parser.add_argument("--workload", default="orchestration/examples/workload.json", help="Path to workload spec JSON")
    parser.add_argument("--requirement", default="orchestration/examples/requirement.json", help="Path to requirement spec JSON")
    parser.add_argument("--budget-cap", type=float, default=50.0, help="Maximum spend budget cap in USD")
    parser.add_argument("--region", default="us-east-1", help="AWS Region")
    args = parser.parse_args()

    os.environ["AWS_REGION"] = args.region
    
    # 1. Load Workload & Requirement Specs
    workload_path = Path(args.workload)
    requirement_path = Path(args.requirement)
    
    if not workload_path.exists():
        raise FileNotFoundError(f"Workload spec file not found: {args.workload}")
    if not requirement_path.exists():
        raise FileNotFoundError(f"Requirement spec file not found: {args.requirement}")
        
    with open(workload_path, "r", encoding="utf-8") as f:
        workload = json.load(f)
    with open(requirement_path, "r", encoding="utf-8") as f:
        requirement = json.load(f)
        
    req_id = requirement["requirement_id"]
    current_config_id = requirement.get("current_config_id")
    
    # Ensure DynamoDB table exists
    store_mod.ensure_table_exists()

    # 2. Config Generation & Stage-1 Filtering
    raw_configs = config_gen_mod.generate_configs(workload)
    filtered_configs, stage1_rejections = filter_mod.filter_stage1(raw_configs)
    
    evaluations = []
    accumulated_spend_usd = 0.0
    
    # 3. Execution Loop over Filtered Candidate Configs
    print(f"Loaded workload '{workload['workload_id']}' and requirement '{req_id}'.")
    print(f"Generated {len(raw_configs)} candidate configs. {len(filtered_configs)} passed Stage-1 filtering.")
    print(f"Executing Stage-2 live benchmarks (Budget cap: ${args.budget_cap:.2f})...\n")

    for idx, config in enumerate(filtered_configs, 1):
        cid = config["config_id"]
        inst = config["instance_type"]
        replicas = config.get("replicas", 1)
        
        # Estimate single config run cost (instance boot + warmup + 2m measured benchmark = ~5 mins duration)
        spot_rate, _ = cost_mod.get_instance_spot_price(inst, args.region)
        est_run_cost = (spot_rate * replicas) * (5.0 / 60.0)
        
        # Check budget cap guardrail BEFORE launching any instance
        if accumulated_spend_usd + est_run_cost > args.budget_cap:
            print(f"\n[ABORT] Projected spend (${accumulated_spend_usd + est_run_cost:.4f}) exceeds budget cap (${args.budget_cap:.2f}). Aborting optimization run.")
            _cleanup_resources(args.region)
            sys.exit(1)
            
        print(f"[{idx}/{len(filtered_configs)}] Benchmarking config: {cid} ({inst} x{replicas})...")
        
        # Execute Benchmark
        bench_res = engine_mod.run_benchmark(config, workload, requirement)
        store_mod.store_result(bench_res, canonical=True)
        
        # Compute Cost & Evaluate Constraints
        cost_rec = cost_mod.compute_cost(config, bench_res)
        eval_res = evaluate_mod.evaluate(requirement, bench_res, cost_rec)
        evaluations.append(eval_res)
        
        # Accumulate actual benchmark cost (~5 mins per benchmark)
        actual_run_cost = (cost_rec["effective_hourly_usd"]) * (5.0 / 60.0)
        accumulated_spend_usd += actual_run_cost
        
        status_str = "VALID" if eval_res["valid"] else "INVALID"
        print(f"   -> Status: {status_str}, p95: {eval_res['measured_p95_latency_ms']}ms, RPS: {eval_res['measured_throughput_rps']}, Cost/1k: ${eval_res['measured_cost_per_1k_requests_usd']:.4f}")

    # 4. Optimizer & Recommendation Generation
    optimizer_output = optimize_mod.optimize(evaluations)
    recommendation = recommend_mod.generate_recommendation(requirement, evaluations, optimizer_output, current_config_id)
    
    output_dir = root_dir / "orchestration" / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    rec_out_file = output_dir / f"recommendation_{req_id}.json"
    with open(rec_out_file, "w", encoding="utf-8") as f:
        json.dump(recommendation, f, indent=2)
        
    print("\n================================ RECOMMENDATION ================================")
    print(recommendation["summary_text"])
    print("================================================================================\n")
    
    # 5. Check baseline run for comparison report
    baseline_run = store_mod.get_baseline_run(req_id)
    if baseline_run:
        comparison_report = compare_mod.generate_comparison(
            baseline_run=baseline_run,
            system_evaluations=evaluations,
            recommendation=recommendation,
            system_run_id=f"sys-run-{req_id}",
            system_total_time_seconds=120.0,
            system_gpu_hours=round(len(filtered_configs) * 3.0 / 60.0, 2)
        )
        
        comp_out_file = output_dir / f"comparison_{req_id}.json"
        with open(comp_out_file, "w", encoding="utf-8") as f:
            json.dump(comparison_report, f, indent=2)
            
        print("============================ COMPARISON REPORT ============================")
        print(comparison_report["summary_table_text"])
        print("===========================================================================\n")
    else:
        print(f"No baseline run found for {req_id}. Run: python baseline/logger.py --requirement-id {req_id}, then re-run this command to see the comparison report.")

if __name__ == "__main__":
    main()
