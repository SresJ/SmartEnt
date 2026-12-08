# Module 2: Autonomous Self-Healing Security Loop — Multi-Phase Implementation Plan

**Project:** SmartEnt / AutoSmart  
**Source Blueprints:** [`docs/module_2_implementation_metrics.md`](../module_2_implementation_metrics.md) & [`docs/plans/connecting_to_module2.md`](connecting_to_module2.md)  
**Target Scope:** Semester VI Major Project — Closed-Loop Auditing, Self-Healing Refactoring, and Empirical Benchmarking

---

## Architectural Target

```mermaid
graph TD
    M1[Module 1 Handoff: .sol + DesignSpec + ABI + Bytecode] --> A[Auditor Node: Slither AST + Mythril Bytecode]
    A --> P[Differential Diagnostic Parser: Strip Low/Info Noise]
    P -->|High/Med > 0 and k < 5| D[Developer Repair Node: Targeted LLM Patch]
    D --> S[Regex Sanitizer + Foundry Sandbox: forge build & forge test]
    S --> A
    P -->|0 High/Med Defects & Tests Pass| OK[Verified Secure Contract]
    P -->|k == 5| ESC[Manual Escalation Flagged]
```

---

## Phase 1: Environment Setup, Core Schemas & State Extensions

**Goal:** Prepare the Python environment, static/symbolic analysis tooling, and typed LangGraph state structures required to carry security diagnostics and iteration metrics.

### Deliverables
1. **Tooling & Environment Verification:**
   - Install `slither-analyzer` and `mythril` in `./venv` (or configure Dockerized scanner runner if system dependencies conflict).
   - Verify `forge` (`forge build` and `forge test`) and `ollama` (`deepseek-coder` / `qwen2.5-coder`) availability.
2. **Pydantic Schemas ([`smartent/core/schema.py`](../../smartent/core/schema.py)):**
   - `AuditFinding`: `tool` (`Slither` | `Mythril` | `FallbackAST`), `severity` (`High` | `Medium` | `Low` | `Informational` | `Optimization`), `swc_id` (e.g., `SWC-107`), `check`, `line_start`, `line_end`, `description`.
   - `RepairDirective`: Filtered, line-referenced JSON instruction passed to the Developer Agent.
   - `IterationMetric`: Per-iteration latencies (`slither_s`, `mythril_s`, `repair_s`, `foundry_s`), raw vs. filtered finding counts, and test pass flags.
3. **Graph State Extensions (`SmartContractState`):**
   - Add `raw_findings`, `repair_directives`, `security_passed`, `tests_passed`, `audit_iteration` (kept separate from Module 1's compile-retry `iteration_count` so Module 2 always gets its full repair budget), `max_audit_iterations` (default `5` per `module_2_implementation_metrics.md`, configurable to `4` per `connecting_to_module2.md`), `scan_mode` (`full` | `slither_only` | `none`), and `metrics_log`.
   - Accept the formal Module 1 Export Package schema (`contract_name`, `solidity_code`, `design_spec`, `build_artifacts`) defined in [`connecting_to_module2.md`](connecting_to_module2.md).

### Exit Criteria
- `SmartContractState` initializes cleanly with Module 2 fields; unit test in `schema.py` passes.

---

## Phase 2: Dual-Scanner Wrappers & Differential Diagnostic Parser

**Goal:** Execute Slither and Mythril reliably with strict resource guardrails, then filter noise into concise, actionable repair directives.

### Deliverables
1. **Scanner Runner (`smartent/security/scanners.py`):**
   - `run_slither_scan(sol_path)`: Executes `slither <file> --json -` with `pragma solidity` version detection (`solc-select` / `solc` matching for older SmartBugs contracts) and wall-clock latency capture.
   - `run_mythril_scan(sol_path, deployed_bytecode=None, timeout=180, max_depth=8)`: Executes `myth analyze` constrained by `--execution-timeout` (120s–180s) and `--max-depth 8` to prevent symbolic path explosion. Uses `.sol` source when line mapping is needed and `deployed_bytecode` (`-c`) when auditing raw Module 1 bytecode artifacts.
   - Graceful fallback detector if a scanner binary is unavailable in an air-gapped/CI environment.
2. **Differential Diagnostic Parser & Semantic Spec Verifier (`smartent/security/diagnostic_parser.py`):**
   - Normalizes Slither and Mythril JSON outputs into the `connecting_to_module2.md` directive schema (`tool`, `severity`, `check`, `line_start`, `line_end`, `diagnostic_summary`).
   - **Severity Thresholding:** Discards `Informational`, `Optimization`, and `Low` findings; retains only `High` and `Medium`.
   - **Cross-Scanner Deduplication:** Deduplicates overlapping Slither + Mythril findings by `(swc_id, line_overlap)` so `Remediation Rate` and `Pre-Heal Count` are not double-counted.
   - **Semantic Intent Check (`design_spec`):** Cross-checks the contract ABI/source against `design_spec` (`roles`, `functions`) to flag authorization bypasses or missing access modifiers that generic scanners miss.
   - **SWC Mapping & Noise Reduction Metric:** Maps checks to `SWC-107`, `SWC-105`, `SWC-104`, `SWC-101`, and computes:
     $$\text{Noise Reduction (\%)} = \frac{\text{Total Raw Findings} - \text{Filtered High/Med Findings}}{\text{Total Raw Findings}} \times 100\%$$

### Exit Criteria
- Running `scanners.py` + `diagnostic_parser.py` on a known-vulnerable contract (e.g., `SWC-107` reentrancy) outputs structured `High`/`Medium` directives and >0% noise reduction.

---

## Phase 3: Foundry Regression Testing & Functional Preservation

**Goal:** Ensure the LLM cannot "cheat" by deleting vulnerable functions (e.g., removing `verifyChip` or `updatePUFMode`) to silence scanner warnings.

### Deliverables
1. **Foundry Test Harness ([`smartent/core/sandbox.py`](../../smartent/core/sandbox.py)):**
   - Extend `test_solidity_compilation()` with dynamic `pragma` compiler version detection and add `run_foundry_tests(solidity_code, test_code, contract_name)` to execute `forge test --json` inside the isolated temporary directory.
   - **ABI Interface Preservation Check:** Compares pre-heal vs. post-heal ABI function signatures so the LLM cannot silence warnings on SmartBugs or custom contracts by deleting functions.
2. **PUF Provenance Test Suite (`smartent/security/puf_test_templates.py`):**
   - Parameterized `.t.sol` test templates keyed by `design_spec["contract_name"]` verifying:
     - `registerChip` enforces `onlyManufacturer` (reverts on unauthorized caller).
     - `verifyChip` returns `true` for enrolled Keccak256 PUF hashes and reverts on mismatch (`InvalidHash`).
     - `updatePUFMode` rotates mode, session ID, and PUF hash cleanly.

### Exit Criteria
- `forge build` and `forge test` both execute in the isolated sandbox and return structured pass/fail results.

---

## Phase 4: Cyclic LangGraph Self-Healing Loop

**Goal:** Connect the Auditor, Diagnostic Parser, Developer Repair, and Foundry Regression nodes into a cyclic LangGraph state machine capped at $k_{max} = 5$.

### Deliverables
1. **Security Repair Prompting ([`smartent/agents/developer_agent.py`](../../smartent/agents/developer_agent.py)):**
   - Add `repair_security_defects_ollama(code, directives, design_spec, test_failures)`: Instructs the local LLM to patch only the flagged lines/vulnerabilities while preserving all PUF provenance functions and `SystemDesignSpec` interfaces.
2. **New Graph Nodes ([`smartent/agents/graph_nodes.py`](../../smartent/agents/graph_nodes.py)):**
   - `auditor_node(state)`: Runs Slither + Mythril (respecting `scan_mode` for ablation), invokes the Differential Diagnostic Parser, and updates `repair_directives`, `security_passed`, and `metrics_log`.
   - `developer_repair_node(state)`: Applies targeted LLM patch from `repair_directives` + `stderr`, increments `iteration_count`, and passes to `regex_sanitizer_node` $\rightarrow$ `sandbox_compilation_node`.
3. **Cyclic Conditional Routing ([`smartent/agents/graph_orchestrator.py`](../../smartent/agents/graph_orchestrator.py)):**
   - Add `should_continue_healing(state)` conditional edge after `auditor_node`:
     - If `security_passed` and `tests_passed`: route to `END`.
     - If `audit_iteration >= max_audit_iterations` ($k_{max} = 5$): route to `END` (mark non-converged).
     - Otherwise: route to `developer_repair_node`.
   - Update `FallbackStateGraphRunner` to support the same conditional cycle if `langgraph` is absent.
4. **Pipeline Integration ([`smartent/pipeline.py`](../../smartent/pipeline.py)):**
   - Support running Module 1 + Module 2 end-to-end and exporting the final verified contract + Module 2 audit report.

### Exit Criteria
- A contract with an injected `SWC-105` / `SWC-107` bug enters the loop, gets patched, passes `forge build` + `forge test`, and exits with `0` High/Medium findings in $< 5$ iterations.

---

## Phase 5: Benchmark Dataset & Automated Metrics Evaluation

**Goal:** Rigorously evaluate Module 2 across 20–30 contracts and generate all empirical tables defined in [`docs/module_2_implementation_metrics.md`](../module_2_implementation_metrics.md).

### Deliverables
1. **Evaluation Dataset (`data/benchmarks/`):**
   - **10–15 SmartBugs Contracts:** Sampled across `SWC-107` (Reentrancy), `SWC-105` (Access Control), `SWC-104` (Unchecked Call), and `SWC-101` (Arithmetic).
   - **10–15 PUF Provenance Contracts:** Module 1-synthesized contracts including variants with injected access-control and state-mutation bugs.
2. **Automated Benchmark Harness (`smartent/security/benchmark.py`):**
   - Runs the 3 ablation configurations across the dataset:
     1. `Module 1 Only` (No Auditor)
     2. `Module 2 (Slither-Only Loop)`
     3. `AutoSmart Full (Slither + Mythril)`
   - Computes and exports:
     - **SWC Remediation Rate** + `Pass@1` / `Pass@3`
     - **Post-Heal Compilation Rate** (`forge build`) & **Unit Test Preservation** (`forge test`)
     - **Per-Stage Latency Breakdown** (Slither, Mythril, Ollama, Foundry)
     - **Convergence & Non-Convergence Rate** ($k_{max} = 5$) + **Diagnostic Parser Noise Reduction %**
3. **Report Export:**
   - Outputs `docs/module_2_evaluation_report.md` and `data/module_2_metrics.json` ready for the Semester VI thesis.

### Exit Criteria
- Benchmark completes across all 20–30 contracts and populates every metric table in Section 5 of `module_2_implementation_metrics.md` with measured values.
