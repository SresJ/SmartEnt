#!/usr/bin/env python3
"""
SmartEnt Main System Entrypoint
Project: An Adaptive Multi-Agent LLM Framework for Automated Smart Contract Generation and Self-Healing Security in Semiconductor Provenance
"""

import sys
import os
import json

# Auto-detect local virtualenv if dependencies are missing from current python
try:
    import pydantic, numpy, langgraph
except ImportError:
    venv_python = os.path.join(os.path.dirname(os.path.abspath(__file__)), "venv", "bin", "python")
    if os.path.exists(venv_python) and sys.executable != venv_python:
        os.execv(venv_python, [venv_python] + sys.argv)

# Add workspace directory to python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from smartent.pipeline import run_pipeline

def main():
    prompt = "Synthesize an access-controlled Reconfigurable PUF semiconductor smart contract for chip provenance with Mode 0 Keccak256 hash verification."
    args = sys.argv[1:]
    
    # Optional --model or -m flag support
    if "--model" in args:
        idx = args.index("--model")
        if idx + 1 < len(args):
            os.environ["SMARTENT_MODEL"] = args[idx + 1]
            args = args[:idx] + args[idx + 2:]
    elif "-m" in args:
        idx = args.index("-m")
        if idx + 1 < len(args):
            os.environ["SMARTENT_MODEL"] = args[idx + 1]
            args = args[:idx] + args[idx + 2:]

    if args:
        prompt = " ".join(args)
        
    pkg = run_pipeline(prompt)

    # Display Generated Smart Contract Code
    solidity_code = pkg.get("solidity_code", "")
    contract_name = pkg.get("contract_name", "SemiconductorTracker")
    print("\n" + "=" * 75)
    print(f"        GENERATED SOLIDITY CODE: {contract_name}.sol        ")
    print("=" * 75)
    print(solidity_code.strip())
    print("=" * 75)

    # Display Grounded Hardware Hashes & Module 2 Manifest
    puf_samples = pkg.get("empirical_puf_dataset", [])
    print("\n" + "=" * 75)
    print("        GROUNDED HARDWARE PUF IDENTITIES & CRYPTOGRAPHIC HASHES         ")
    print("=" * 75)
    for idx, chip in enumerate(puf_samples, 1):
        print(f"Chip #{chip.get('chip_id')} (Mode {chip.get('mode')}, Session #{chip.get('session_id')}):")
        print(f"  ├─ Hardware Root:       {chip.get('source_dataset')}")
        print(f"  ├─ Off-chain Keccak256: {chip.get('puf_hash')}")
        print(f"  └─ Custodial Owner:     {chip.get('current_owner')}")
    print("=" * 75)

    print("\n" + "=" * 75)
    print("             Empirical Multi-Agent Module 2 Handoff Manifest             ")
    print("=" * 75)
    summary = {
        "contract_name": pkg.get("contract_name"),
        "compilation_passed": pkg.get("compilation_passed"),
        "design_spec": pkg.get("design_spec"),
        "empirical_puf_samples_count": len(puf_samples),
        "primary_puf_hash": puf_samples[0].get("puf_hash") if puf_samples else None,
        "build_artifacts_summary": {
            "abi_items": len(pkg.get("build_artifacts", {}).get("abi", [])),
            "bytecode_prefix": str(pkg.get("build_artifacts", {}).get("bytecode", ""))[:42] + "...",
            "deployed_bytecode_prefix": str(pkg.get("build_artifacts", {}).get("deployed_bytecode", ""))[:42] + "...",
            "compiler_version": pkg.get("build_artifacts", {}).get("compiler_version"),
            "optimizer_runs": pkg.get("build_artifacts", {}).get("optimizer_runs")
        },
        "total_graph_steps": len(pkg.get("execution_history", []))
    }
    print(json.dumps(summary, indent=2))
    print("=" * 75)

if __name__ == "__main__":
    main()
