#!/usr/bin/env python3
"""
SmartEnt Dual-Scanner Wrapper (Slither AST + Mythril Bytecode Symbolic Execution)
Project: An Adaptive Multi-Agent LLM Framework for Automated Smart Contract Generation and Self-Healing Security in Semiconductor Provenance
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from typing import Any, Dict, List, Optional

try:
    from smartent.core.schema import AuditFinding, ScanMode, SeverityLevel
except ImportError:
    from schema import AuditFinding, ScanMode, SeverityLevel


SLITHER_CHECK_TO_SWC: Dict[str, str] = {
    "reentrancy-eth": "SWC-107",
    "reentrancy-no-eth": "SWC-107",
    "reentrancy-benign": "SWC-107",
    "reentrancy-events": "SWC-107",
    "reentrancy-unlimited-gas": "SWC-107",
    "arbitrary-send-eth": "SWC-105",
    "arbitrary-send-erc20": "SWC-105",
    "suicidal": "SWC-106",
    "unprotected-upgrade": "SWC-105",
    "tx-origin": "SWC-115",
    "unchecked-lowlevel": "SWC-104",
    "unchecked-send": "SWC-104",
    "unchecked-transfer": "SWC-104",
    "divide-before-multiply": "SWC-101",
    "weak-prng": "SWC-120",
    "controlled-delegatecall": "SWC-112",
}


def detect_pragma_version(solidity_code: str, default: str = "0.8.20") -> str:
    """Extracts Solidity compiler version from `pragma solidity ...;`."""
    match = re.search(r"pragma\s+solidity\s+[^;]*?(\d+\.\d+\.\d+)", solidity_code or "")
    return match.group(1) if match else default


def _resolve_venv_bin(binary_name: str) -> Optional[str]:
    """Finds a CLI binary in the local venv/bin or system PATH."""
    venv_bin = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "venv", "bin", binary_name)
    if os.path.exists(venv_bin):
        return venv_bin
    return shutil.which(binary_name)


def _normalize_severity(raw_severity: str) -> SeverityLevel:
    s = (raw_severity or "").strip().lower()
    if s in ("high", "critical"):
        return SeverityLevel.HIGH
    if s == "medium":
        return SeverityLevel.MEDIUM
    if s == "low":
        return SeverityLevel.LOW
    if s == "optimization":
        return SeverityLevel.OPTIMIZATION
    return SeverityLevel.INFORMATIONAL


def _build_scanner_env(bin_path: Optional[str] = None, solc_version: Optional[str] = None) -> Dict[str, str]:
    """Ensures venv/bin and ~/.foundry/bin are on PATH, and optionally sets SOLC_VERSION."""
    env = os.environ.copy()
    extra_dirs = []
    if bin_path:
        extra_dirs.append(os.path.dirname(bin_path))
    venv_bin_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "venv", "bin")
    if os.path.exists(venv_bin_dir):
        extra_dirs.append(venv_bin_dir)
    foundry_bin = os.path.expanduser("~/.foundry/bin")
    if os.path.exists(foundry_bin):
        extra_dirs.append(foundry_bin)
    env["PATH"] = os.pathsep.join(extra_dirs + [env.get("PATH", "")])
    if solc_version:
        env["SOLC_VERSION"] = solc_version
    return env


def _compile_runtime_bytecode(solidity_code: str, contract_name: str = "Contract") -> Optional[str]:
    """Compiles Solidity locally with `solc --bin-runtime` so Mythril needs no network."""
    solc_bin = _resolve_venv_bin("solc")
    if not solc_bin or not solidity_code.strip():
        return None
    pragma_ver = detect_pragma_version(solidity_code)
    env = _build_scanner_env(solc_bin, solc_version=pragma_ver)
    with tempfile.TemporaryDirectory(prefix="smartent_solc_") as tmp_dir:
        sol_path = os.path.join(tmp_dir, f"{contract_name}.sol")
        with open(sol_path, "w") as f:
            f.write(solidity_code)
        try:
            proc = subprocess.run([solc_bin, "--bin-runtime", sol_path], env=env, capture_output=True, text=True, timeout=20)
            if proc.returncode == 0:
                # Match the specific target contract section if multiple contracts exist in file
                sections = re.split(r"=======\s*([^=]+?)\s*=======", proc.stdout)
                fallback_hex = None
                for i in range(1, len(sections) - 1, 2):
                    header = sections[i].strip()
                    body = sections[i + 1]
                    hex_lines = [l.strip() for l in body.splitlines() if l.strip() and not l.startswith("Binary")]
                    if hex_lines and all(c in "0123456789abcdefABCDEF" for c in hex_lines[-1]):
                        candidate = "0x" + hex_lines[-1]
                        fallback_hex = candidate
                        if header.endswith(f":{contract_name}"):
                            return candidate
                if fallback_hex:
                    return fallback_hex
        except Exception:
            pass
    return None


def run_slither_scan(
    solidity_code: str,
    contract_name: str = "Contract",
    timeout: int = 60
) -> Dict[str, Any]:
    """
    Executes Slither static analysis on Solidity source in an isolated temp directory.
    Returns normalized AuditFindings and execution latency.
    """
    start = time.perf_counter()
    slither_bin = _resolve_venv_bin("slither")
    if not slither_bin:
        return {
            "tool": "Slither",
            "available": False,
            "success": False,
            "latency_s": round(time.perf_counter() - start, 4),
            "findings": [],
            "error": "Slither binary not found."
        }

    pragma_ver = detect_pragma_version(solidity_code)
    env = _build_scanner_env(slither_bin, solc_version=pragma_ver)
    with tempfile.TemporaryDirectory(prefix="smartent_slither_") as tmp_dir:
        sol_path = os.path.join(tmp_dir, f"{contract_name}.sol")
        with open(sol_path, "w") as f:
            f.write(solidity_code)

        cmd = [slither_bin, sol_path, "--json", "-"]
        try:
            proc = subprocess.run(
                cmd,
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            stdout_text = proc.stdout.strip()
            findings: List[AuditFinding] = []

            if stdout_text:
                data = json.loads(stdout_text)
                detectors = (data.get("results") or {}).get("detectors") or []
                for det in detectors:
                    check = det.get("check", "unknown-check")
                    sev = _normalize_severity(det.get("impact", "Informational"))
                    swc_id = SLITHER_CHECK_TO_SWC.get(check, "SWC-000")
                    line_start, line_end = 0, 0
                    for elem in det.get("elements", []):
                        lines = ((elem.get("source_mapping") or {}).get("lines")) or []
                        if lines:
                            line_start = min(lines)
                            line_end = max(lines)
                            break
                    findings.append(AuditFinding(
                        tool="Slither",
                        severity=sev,
                        swc_id=swc_id,
                        check=check,
                        line_start=line_start,
                        line_end=line_end,
                        description=(det.get("description") or "").strip()
                    ))

                return {
                    "tool": "Slither",
                    "available": True,
                    "success": True,
                    "latency_s": round(time.perf_counter() - start, 4),
                    "findings": findings,
                    "error": ""
                }

            return {
                "tool": "Slither",
                "available": True,
                "success": False,
                "latency_s": round(time.perf_counter() - start, 4),
                "findings": [],
                "error": proc.stderr.strip() or f"Slither exited {proc.returncode} with no JSON output."
            }
        except subprocess.TimeoutExpired:
            return {
                "tool": "Slither",
                "available": True,
                "success": False,
                "latency_s": round(time.perf_counter() - start, 4),
                "findings": [],
                "error": f"Slither timed out after {timeout}s."
            }
        except Exception as e:
            return {
                "tool": "Slither",
                "available": True,
                "success": False,
                "latency_s": round(time.perf_counter() - start, 4),
                "findings": [],
                "error": f"Slither exception: {e}"
            }


def run_mythril_scan(
    solidity_code: str = "",
    contract_name: str = "Contract",
    deployed_bytecode: Optional[str] = None,
    timeout: int = 180,
    max_depth: int = 8
) -> Dict[str, Any]:
    """
    Executes Mythril symbolic execution via Docker (`mythril/myth`) or local `myth` CLI.
    Supports both `.sol` source analysis (for line mapping) and `-c <deployed_bytecode>`.
    """
    start = time.perf_counter()
    docker_bin = shutil.which("docker")
    myth_bin = _resolve_venv_bin("myth")

    if not docker_bin and not myth_bin:
        return {
            "tool": "Mythril",
            "available": False,
            "success": False,
            "latency_s": round(time.perf_counter() - start, 4),
            "findings": [],
            "error": "Neither Docker nor Mythril CLI found."
        }

    with tempfile.TemporaryDirectory(prefix="smartent_mythril_") as tmp_dir:
        runtime_hex = deployed_bytecode
        if not runtime_hex and solidity_code.strip():
            runtime_hex = _compile_runtime_bytecode(solidity_code, contract_name=contract_name)

        use_bytecode = bool(runtime_hex and runtime_hex.strip() and runtime_hex.strip() != "0x")
        if not use_bytecode and solidity_code.strip():
            sol_filename = f"{contract_name}.sol"
            sol_path = os.path.join(tmp_dir, sol_filename)
            with open(sol_path, "w") as f:
                f.write(solidity_code)
        elif not use_bytecode:
            return {
                "tool": "Mythril",
                "available": True,
                "success": False,
                "latency_s": round(time.perf_counter() - start, 4),
                "findings": [],
                "error": "No Solidity source or runtime bytecode provided to Mythril."
            }

        if myth_bin:
            base_cmd = [myth_bin, "analyze"]
            target_args = ["-c", runtime_hex] if use_bytecode else [sol_path]
        else:
            base_cmd = [docker_bin, "run", "--rm"]
            if not use_bytecode:
                base_cmd += ["-v", f"{tmp_dir}:/work"]
            base_cmd += ["mythril/myth", "analyze"]
            target_args = ["-c", runtime_hex] if use_bytecode else [f"/work/{sol_filename}"]

        cmd = base_cmd + target_args + [
            "--execution-timeout", str(timeout),
            "--max-depth", str(max_depth),
            "-o", "json"
        ]

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout + 30
            )
            stdout_text = proc.stdout.strip()
            findings: List[AuditFinding] = []

            if stdout_text:
                # Extract JSON object in case of leading warnings
                json_start = stdout_text.find("{")
                if json_start != -1:
                    data = json.loads(stdout_text[json_start:])
                    if data.get("success") is False:
                        return {
                            "tool": "Mythril",
                            "available": True,
                            "success": False,
                            "latency_s": round(time.perf_counter() - start, 4),
                            "findings": [],
                            "error": str(data.get("error") or "Mythril reported success=false")
                        }
                    for issue in data.get("issues") or []:
                        raw_swc = str(issue.get("swc-id", "000")).strip()
                        swc_id = raw_swc if raw_swc.startswith("SWC-") else f"SWC-{raw_swc}"
                        line_no = int(issue.get("lineno") or 0)
                        findings.append(AuditFinding(
                            tool="Mythril",
                            severity=_normalize_severity(issue.get("severity", "Medium")),
                            swc_id=swc_id,
                            check=issue.get("title", "mythril-issue").lower().replace(" ", "-"),
                            line_start=line_no,
                            line_end=line_no,
                            description=(issue.get("description") or issue.get("title") or "").strip()
                        ))
                    return {
                        "tool": "Mythril",
                        "available": True,
                        "success": True,
                        "latency_s": round(time.perf_counter() - start, 4),
                        "findings": findings,
                        "error": ""
                    }

            return {
                "tool": "Mythril",
                "available": True,
                "success": False,
                "latency_s": round(time.perf_counter() - start, 4),
                "findings": [],
                "error": proc.stderr.strip() or f"Mythril exited {proc.returncode} with no JSON output."
            }
        except subprocess.TimeoutExpired:
            return {
                "tool": "Mythril",
                "available": True,
                "success": False,
                "latency_s": round(time.perf_counter() - start, 4),
                "findings": [],
                "error": f"Mythril timed out after {timeout}s."
            }
        except Exception as e:
            return {
                "tool": "Mythril",
                "available": True,
                "success": False,
                "latency_s": round(time.perf_counter() - start, 4),
                "findings": [],
                "error": f"Mythril exception: {e}"
            }


def run_fallback_ast_scan(solidity_code: str) -> List[AuditFinding]:
    """
    Lightweight deterministic pattern scanner used only when external scanners
    (Slither/Mythril) fail or are unavailable in an isolated sandbox.
    """
    findings: List[AuditFinding] = []
    lines = (solidity_code or "").splitlines()
    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        if "tx.origin" in stripped:
            findings.append(AuditFinding(
                tool="FallbackAST",
                severity=SeverityLevel.MEDIUM,
                swc_id="SWC-115",
                check="tx-origin",
                line_start=idx,
                line_end=idx,
                description="Use of tx.origin for authorization is vulnerable to phishing."
            ))
        if re.search(r"\.call\s*\{?\s*value\s*:", stripped) or ".call.value(" in stripped:
            findings.append(AuditFinding(
                tool="FallbackAST",
                severity=SeverityLevel.HIGH,
                swc_id="SWC-107",
                check="reentrancy-eth",
                line_start=idx,
                line_end=idx,
                description="External Ether call detected; verify Checks-Effects-Interactions or ReentrancyGuard."
            ))
        if "selfdestruct(" in stripped or "suicide(" in stripped:
            findings.append(AuditFinding(
                tool="FallbackAST",
                severity=SeverityLevel.HIGH,
                swc_id="SWC-106",
                check="suicidal",
                line_start=idx,
                line_end=idx,
                description="Unprotected or dangerous selfdestruct call detected."
            ))
    return findings


def run_dual_scan(
    solidity_code: str,
    contract_name: str = "Contract",
    deployed_bytecode: Optional[str] = None,
    scan_mode: str = ScanMode.FULL.value,
    slither_timeout: int = 60,
    mythril_timeout: int = 120,
    mythril_max_depth: int = 8
) -> Dict[str, Any]:
    """
    Orchestrates Slither and Mythril scans according to `scan_mode` (`full` | `slither_only` | `none`).
    """
    mode = ScanMode(scan_mode)
    if mode == ScanMode.NONE:
        return {
            "findings": [],
            "slither_s": 0.0,
            "mythril_s": 0.0,
            "scanners_run": []
        }

    all_findings: List[AuditFinding] = []
    scanners_run: List[str] = []
    slither_res = run_slither_scan(solidity_code, contract_name=contract_name, timeout=slither_timeout)
    slither_s = slither_res["latency_s"]
    if slither_res["success"]:
        all_findings.extend(slither_res["findings"])
        scanners_run.append("Slither")

    mythril_s = 0.0
    if mode == ScanMode.FULL:
        myth_res = run_mythril_scan(
            solidity_code=solidity_code,
            contract_name=contract_name,
            deployed_bytecode=deployed_bytecode,
            timeout=mythril_timeout,
            max_depth=mythril_max_depth
        )
        mythril_s = myth_res["latency_s"]
        if myth_res["success"]:
            all_findings.extend(myth_res["findings"])
            scanners_run.append("Mythril")

    if not scanners_run:
        all_findings.extend(run_fallback_ast_scan(solidity_code))
        scanners_run.append("FallbackAST")

    return {
        "findings": all_findings,
        "slither_s": slither_s,
        "mythril_s": mythril_s,
        "scanners_run": scanners_run
    }
