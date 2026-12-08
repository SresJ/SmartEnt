# Connection Specification: Module 1 (Semester V) to Module 2 (Semester VI)

## Overview
This specification defines the formal interface, export data schema, and execution boundaries between **Module 1** (Semester V: Foundational Code Generation Engine) and **Module 2** (Semester VI: Autonomous Self-Healing Security Loop) within the Semiconductor Provenance Multi-Agent Framework.

---

## Architectural Handoff Pipeline

```mermaid
graph TD
    subgraph Module 1 [Module 1: Semester V - Code Generation Engine]
        M1_1[Architect Node: Systems Analyst] --> M1_2[Developer Node: Web3 HW Engineer]
        M1_2 --> M1_3[Foundry Sandbox Compilation: forge build]
        M1_3 --> M1_4[Compilation Check Passed]
    end

    M1_4 --> Handoff[Handoff Artifacts: Source Code + SystemDesignSpec + ABI + Bytecode]

    subgraph Module 2 [Module 2: Semester VI - Autonomous Self-Healing Security Loop]
        Handoff --> M2_1[Auditor Agent Node: Adversarial Critic]
        M2_1 --> M2_2a[Slither: AST & Taint Static Analysis]
        M2_1 --> M2_2b[Mythril: EVM Bytecode Symbolic Execution]
        M2_2a --> M2_3[Differential Diagnostic Parser & Severity Filter]
        M2_2b --> M2_3
        M2_3 -->|Actionable High/Med Vulnerabilities| M2_4[Iterative Self-Correction Repair Loop]
        M2_4 -->|Patched Code| M1_3
        M2_3 -->|Zero Critical/High/Med Defects| M2_5[Verified Secure Semiconductor Smart Contract]
    end
```

---

## Handshake Protocol & Export Data Schema

### 1. Module 1 Export Package (Artifact Schema)

Module 1 exports a structured JSON payload containing all artifacts required by both source-level and bytecode-level analysis tools:

```json
{
  "contract_name": "WaferProvenanceRegistry",
  "solidity_code": "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.20;\n...",
  "design_spec": {
    "target_workflow": "Fab-to-OSAT Handover",
    "roles": ["FoundryAdmin", "OSATOperator", "TestFacilityVerifier"],
    "state_entities": ["WaferBatch", "ChipLot", "PUFVerificationRecord"],
    "events": ["WaferLogged", "PUFSignatureVerified", "OwnershipTransferred"]
  },
  "build_artifacts": {
    "abi": [ /* Compiled ABI JSON from Foundry */ ],
    "bytecode": "0x608060405234801561001057600080fd5b50...",
    "deployed_bytecode": "0x60806040526004361061003f57600035...",
    "compiler_version": "0.8.20",
    "optimizer_runs": 200
  }
}
```

* **`solidity_code`:** Clean, compilable source code analyzed directly by Slither.
* **`design_spec`:** Functional architecture used by the Auditor Agent to establish semantic intent and detect authorization bypasses.
* **`build_artifacts.bytecode` & `deployed_bytecode`:** Raw compiled EVM bytecode required by Mythril to perform symbolic execution.

---

## Module 2 Consumption & Analysis Protocol

### 1. Dual Scanner Execution Strategy

* **Slither (Source-Level):** Evaluates AST, data-flow, and taint graphs for access control vulnerabilities and state inconsistencies.
* **Mythril (Bytecode-Level):** Symbolically executes execution branches on `deployed_bytecode` within a sandboxed runtime to detect deep path-dependent exploits.
* *Execution Guardrail:* Mythril commands must be constrained with an execution timeout (e.g., `--execution-timeout 180`) and a limited transaction depth (`--max-depth 8`) to prevent symbolic path explosion.

### 2. Differential Diagnostic Parser & Severity Filtering

To prevent infinite repair loops driven by minor style or informational warnings:

* **Severity Thresholding:** The parser extracts issues and discards `Informational` and `Optimization` tags, surfacing only `High` and `Medium` severity findings to the LLM context.
* **Line Offset Mapping:** Scanners output line numbers and variable scopes; the parser maps these diagnostic flags into structured repair directives:
```json
{
  "tool": "Slither",
  "severity": "High",
  "check": "arbitrary-send-erc20",
  "line_start": 42,
  "line_end": 48,
  "diagnostic_summary": "Unprotected transfer of wafer token without verifying OSAT signature."
}
```

### 3. Convergence & Termination Parameters

* **Iteration Cap:** The self-correction loop is bounded to a maximum of **4 repair cycles** per contract to ensure predictable runtime and compute budgets.
* **Escalation Path:** If vulnerabilities persist after 4 cycles, the state graph drops out of the automated loop and flags the artifact for manual verification.