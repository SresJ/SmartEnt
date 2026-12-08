#!/usr/bin/env python3
"""
SmartEnt RAG Vector Store & PUF CRP Grounding Retriever Module
Project: An Adaptive Multi-Agent LLM Framework for Automated Smart Contract Generation and Self-Healing Security in Semiconductor Provenance
"""

import json
import os
from typing import Dict, Any, List

try:
    from smartent.puf.puf_engine import generate_empirical_puf_dataset, export_puf_dataset_json
except ImportError:
    from puf_engine import generate_empirical_puf_dataset, export_puf_dataset_json


def load_or_generate_puf_dataset(filepath: str = "puf_dataset.json") -> List[Dict[str, Any]]:
    """Loads dataset records from JSON file or generates a fresh set if absent."""
    # Check data/ folder if relative path
    candidate_paths = [
        filepath,
        os.path.join("data", filepath) if not os.path.isabs(filepath) else filepath
    ]
    for path in candidate_paths:
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    data = json.load(f)
                    return data.get("records", [])
            except Exception:
                pass
    return generate_empirical_puf_dataset(5)


def retrieve_grounded_puf_context(dataset_filepath: str = "puf_dataset.json") -> Dict[str, Any]:
    """
    Retrieves grounded context containing empirical 256-bit Keccak256 PUF CRP hashes
    and OpenZeppelin access control patterns to inject into the Developer Node graph state.
    """
    records = load_or_generate_puf_dataset(dataset_filepath)
    
    sample_hashes = [r["puf_hash"] for r in records[:3]]
    
    context = {
        "puf_dataset_metadata": {
            "puf_type": "Reconfigurable Mode 0 PUF",
            "hash_algorithm": "Keccak256",
            "baseline_mode": 0,
            "sample_record_count": len(records)
        },
        "sample_puf_hashes": sample_hashes,
        "sample_chip_records": records[:3],
        "pattern_snippets": [
            {
                "title": "AccessControl Roles Definition",
                "category": "AccessControl",
                "content": "bytes32 public constant MANUFACTURER_ROLE = keccak256('MANUFACTURER_ROLE');"
            },
            {
                "title": "Reconfigurable PUF Mode Update Pattern",
                "category": "PUFReconfiguration",
                "content": "function updatePUFMode(uint256 chipId, uint8 newMode, uint256 newSessionId, bytes32 newPufHash) external onlyManufacturer"
            },
            {
                "title": "PUF Hash Authentication Pattern",
                "category": "PUFAuthentication",
                "content": "function verifyChip(uint256 chipId, bytes32 submittedHash) external view returns (bool)"
            }
        ]
    }
    
    return context


if __name__ == "__main__":
    print("=" * 65)
    print(" SmartEnt - RAG Vector Store & PUF Retriever Test ")
    print("=" * 65)
    
    ctx = retrieve_grounded_puf_context()
    print(f"Dataset Metadata: {ctx['puf_dataset_metadata']}")
    print(f"Retrieved Sample Keccak256 Hashes ({len(ctx['sample_puf_hashes'])} hashes):")
    for idx, h in enumerate(ctx['sample_puf_hashes'], 1):
        print(f"  {idx}. {h}")
    print(f"Retrieved Pattern Snippets: {len(ctx['pattern_snippets'])} snippets")
    print("=" * 65)
