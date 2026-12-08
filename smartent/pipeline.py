#!/usr/bin/env python3
"""
SmartEnt Pipeline Driver & Multi-Agent Verification Engine
Project: An Adaptive Multi-Agent LLM Framework for Automated Smart Contract Generation and Self-Healing Security in Semiconductor Provenance
"""

import json
import os
import sys

# Auto-populate system PATH with Foundry and Ollama user binary directories
for p in [os.path.expanduser("~/.foundry/bin"), os.path.expanduser("~/.local/bin")]:
    if os.path.exists(p) and p not in os.environ.get("PATH", ""):
        os.environ["PATH"] = f"{p}:{os.environ.get('PATH', '')}"

try:
    from smartent.core.sandbox import check_dependencies as check_foundry_dependencies
    from smartent.core.ollama_client import check_ollama_status
    from smartent.core.schema import create_initial_state
    from smartent.agents.graph_orchestrator import build_orchestration_graph, LANGGRAPH_AVAILABLE
    from smartent.puf.puf_engine import export_puf_dataset_json, generate_empirical_puf_dataset
    from smartent.puf.rag_retriever import retrieve_grounded_puf_context
except ImportError:
    from sandbox import check_dependencies as check_foundry_dependencies
    from ollama_client import check_ollama_status
    from schema import create_initial_state
    from graph_orchestrator import build_orchestration_graph, LANGGRAPH_AVAILABLE
    from puf_engine import export_puf_dataset_json, generate_empirical_puf_dataset
    from rag_retriever import retrieve_grounded_puf_context


def run_pipeline(prompt: str) -> dict:
    """
    Executes the full SmartEnt Pipeline:
    1. Pre-processes empirical Mode 0 Reconfigurable PUF dataset and computes off-chain 256-bit Keccak256 hashes (`eth-hash`).
    2. Loads grounded context via RAG retriever store (`rag_retriever.py`).
    3. Invokes compiled Multi-Agent LangGraph State Machine (Architect -> RAG Retriever -> Developer Agent -> Regex Sanitizer -> Sandbox).
    4. Compiles synthesized `SemiconductorTracker.sol` via sandboxed `forge build`.
    5. Extracts ABI, EVM bytecode, and deployed bytecode into Module 2 Handoff Package JSON.
    """
    print("=" * 75)
    print("   SmartEnt: Empirical PUF Dataset Integration & RAG Grounding Engine   ")
    print("=" * 75)

    # Step 1: Pre-process empirical PUF CRP dataset
    print("\n[Step 1] Pre-Processing Empirical 'Mode 0' Reconfigurable PUF Dataset...")
    dataset_json_path = export_puf_dataset_json("puf_dataset.json")
    dataset_samples = generate_empirical_puf_dataset(3)
    print(f"         • Exported JSON Fixture: {dataset_json_path}")
    print(f"         • Computed Off-Chain Keccak256 Hashes ({len(dataset_samples)} samples):")
    for idx, rec in enumerate(dataset_samples, 1):
        print(f"            {idx}. Chip #{rec['chip_id']} -> {rec['puf_hash']} (Mode {rec['mode']})")

    # Step 2: Environment & RAG Retrieval Check
    print("\n[Step 2] Validating RAG Retriever & Compute Infrastructure...")
    rag_context = retrieve_grounded_puf_context("puf_dataset.json")
    print(f"         • Grounded RAG Hashes:  {len(rag_context['sample_puf_hashes'])} hashes loaded")
    print(f"         • Pattern Snippets:     {len(rag_context['pattern_snippets'])} snippets loaded")

    ollama_info = check_ollama_status()
    print(f"         • Ollama Endpoint:       {ollama_info['url']} (Running: {ollama_info['running']})")
    foundry_ok = check_foundry_dependencies()
    print(f"         • Foundry CLI (`forge`): {'[✓] Available' if foundry_ok else '[!] Missing'}")

    # Step 3: State Graph Execution
    print(f"\n[Step 3] Executing Compiled Multi-Agent Graph for Prompt:\n         '{prompt}'")
    initial_state = create_initial_state(prompt)
    app = build_orchestration_graph()
    final_state = app.invoke(initial_state)

    # Step 4: Execution Trace
    print("\n[Step 4] State Machine Sequential Trace:")
    for idx, trace in enumerate(final_state["history"], 1):
        print(f"         Step {idx} [{trace['node']} / {trace['sender']}]:")
        print(f"                └─ {trace['action']}")

    # Step 5: Compilation Verification & Module 2 Handoff Package
    print(f"\n[Step 5] Foundry Sandbox Compilation Result: Passed = {final_state['compilation_passed']}")
    if final_state["compilation_passed"]:
        arts = final_state.get("build_artifacts") or {}
        print("         [✓] Clean Compilation Achieved (0 syntax or type errors)!")
        print(f"         ✓ Compiled ABI Elements:     {len(arts.get('abi', []))} items")
        print(f"         ✓ EVM Bytecode Length:        {len(arts.get('bytecode', ''))} hex characters")
        print(f"         ✓ Deployed Bytecode Length:   {len(arts.get('deployed_bytecode', ''))} hex characters")
        print(f"         ✓ Target Compiler Version:    {arts.get('compiler_version', '0.8.20')}")
        print("         ✓ Empirical Grounding verified and ready for Module 2 handoff package.")
    else:
        print("         [✗] Sandbox Compilation Failed. Stderr output:")
        print(final_state.get("stderr", "No error details."))

    handoff_package = {
        "contract_name": final_state.get("design_spec", {}).get("contract_name", "SemiconductorTracker"),
        "solidity_code": final_state.get("sanitized_code") or final_state.get("generated_code"),
        "design_spec": final_state.get("design_spec"),
        "empirical_puf_dataset": dataset_samples,
        "build_artifacts": final_state.get("build_artifacts"),
        "compilation_passed": final_state.get("compilation_passed"),
        "execution_history": final_state.get("history")
    }

    return handoff_package


if __name__ == "__main__":
    prompt = "Synthesize an access-controlled Reconfigurable PUF semiconductor smart contract for chip provenance with Mode 0 Keccak256 hash verification."
    pkg = run_pipeline(prompt)

    print("\n" + "=" * 75)
    print("             Empirical Multi-Agent Module 2 Handoff Manifest             ")
    print("=" * 75)
    summary = {
        "contract_name": pkg.get("contract_name"),
        "compilation_passed": pkg.get("compilation_passed"),
        "design_spec": pkg.get("design_spec"),
        "empirical_puf_samples_count": len(pkg.get("empirical_puf_dataset", [])),
        "sample_puf_hash": pkg.get("empirical_puf_dataset", [{}])[0].get("puf_hash"),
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
