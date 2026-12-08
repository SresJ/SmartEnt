#!/usr/bin/env python3
"""
SmartEnt Foundry Sandbox & EVM Compilation Verification Engine
Project: An Adaptive Multi-Agent LLM Framework for Automated Smart Contract Generation and Self-Healing Security in Semiconductor Provenance
"""

import os
import sys
import json
import subprocess
import tempfile
import shutil
from typing import Dict, Any, Optional

try:
    from smartent.core.schema import BuildArtifacts
except ImportError:
    from schema import BuildArtifacts

# Auto-populate system PATH with user binary directories (Foundry & Ollama)
for p in [os.path.expanduser("~/.foundry/bin"), os.path.expanduser("~/.local/bin")]:
    if os.path.exists(p) and p not in os.environ.get("PATH", ""):
        os.environ["PATH"] = f"{p}:{os.environ.get('PATH', '')}"


def check_dependencies() -> bool:
    """Checks whether `forge` executable is accessible in current system PATH."""
    forge_path = shutil.which("forge")
    if forge_path:
        print(f"[✓] Foundry CLI found at: {forge_path}")
        return True
    else:
        print("[!] Warning: Foundry CLI (`forge`) not found in PATH.")
        return False


def test_solidity_compilation(
    solidity_code: str,
    target_contract_name: str = "SemiconductorTracker",
    compiler_version: str = "0.8.20"
) -> Dict[str, Any]:
    """
    Executes an isolated Foundry build sandbox:
    1. Creates a temporary project directory.
    2. Writes `foundry.toml` configuration and target `.sol` source file.
    3. Runs `forge build --extra-output abi bytecode deployedBytecode`.
    4. Parses compiled JSON output artifacts for EVM ABI, Bytecode, and errors.
    """
    result = {
        "success": False,
        "stdout": "",
        "stderr": "",
        "exit_code": -1,
        "build_artifacts": BuildArtifacts().model_dump()
    }

    if not solidity_code or not solidity_code.strip():
        result["stderr"] = "Empty Solidity code passed to compilation sandbox."
        return result

    with tempfile.TemporaryDirectory(prefix="smartent_sandbox_") as tmp_dir:
        src_dir = os.path.join(tmp_dir, "src")
        out_dir = os.path.join(tmp_dir, "out")
        os.makedirs(src_dir, exist_ok=True)
        
        # Write foundry.toml
        toml_content = f"""[profile.default]
src = 'src'
out = 'out'
solc_version = '{compiler_version}'
optimizer = true
optimizer_runs = 200
"""
        with open(os.path.join(tmp_dir, "foundry.toml"), "w") as f:
            f.write(toml_content)
            
        # Write target contract file
        sol_filepath = os.path.join(src_dir, f"{target_contract_name}.sol")
        with open(sol_filepath, "w") as f:
            f.write(solidity_code)
            
        # Execute forge build CLI command
        cmd = ["forge", "build"]
        
        try:
            proc = subprocess.run(
                cmd,
                cwd=tmp_dir,
                capture_output=True,
                text=True,
                timeout=30
            )
            result["stdout"] = proc.stdout
            result["stderr"] = proc.stderr
            result["exit_code"] = proc.returncode
            
            if proc.returncode == 0:
                result["success"] = True
                
                # Locate compiled artifact JSON file
                artifact_file = os.path.join(out_dir, f"{target_contract_name}.sol", f"{target_contract_name}.json")
                if os.path.exists(artifact_file):
                    with open(artifact_file, "r") as af:
                        data = json.load(af)
                        
                    abi = data.get("abi", [])
                    bytecode_obj = data.get("bytecode", {})
                    bytecode_hex = bytecode_obj.get("object", "") if isinstance(bytecode_obj, dict) else str(bytecode_obj)
                    
                    dep_bytecode_obj = data.get("deployedBytecode", {})
                    dep_bytecode_hex = dep_bytecode_obj.get("object", "") if isinstance(dep_bytecode_obj, dict) else str(dep_bytecode_obj)
                    
                    artifacts = BuildArtifacts(
                        abi=abi,
                        bytecode=bytecode_hex,
                        deployed_bytecode=dep_bytecode_hex,
                        compiler_version=compiler_version,
                        optimizer_runs=200
                    )
                    result["build_artifacts"] = artifacts.model_dump()
            else:
                result["success"] = False

        except subprocess.TimeoutExpired:
            result["stderr"] = "Foundry `forge build` execution timed out (30s limit)."
        except Exception as e:
            result["stderr"] = f"Sandbox execution exception: {str(e)}"

    return result


if __name__ == "__main__":
    print("=" * 65)
    print(" SmartEnt Core - Foundry Sandbox Compilation Test ")
    print("=" * 65)
    
    foundry_installed = check_dependencies()
    sample_code = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract SandboxTest {
    uint256 public chipCount;
    event ChipAdded(uint256 indexed id);

    function addChip(uint256 id) external {
        chipCount += id;
        emit ChipAdded(id);
    }
}"""

    if foundry_installed:
        res = test_solidity_compilation(sample_code, "SandboxTest")
        print(f"Compilation Passed: {res['success']}")
        print(f"Exit Code:          {res['exit_code']}")
        print(f"ABI Elements:       {len(res['build_artifacts']['abi'])}")
        print(f"Bytecode Length:    {len(res['build_artifacts']['bytecode'])} chars")
    else:
        print("[!] Skipping compilation test because `forge` is not installed.")
    print("=" * 65)
