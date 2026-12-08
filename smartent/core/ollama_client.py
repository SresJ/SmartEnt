#!/usr/bin/env python3
"""
SmartEnt Local Ollama REST Client & Code Sanitization Engine
Project: An Adaptive Multi-Agent LLM Framework for Automated Smart Contract Generation and Self-Healing Security in Semiconductor Provenance
"""

import json
import re
import sys
import os
import urllib.request
import urllib.error
from typing import Dict, Any, Tuple, Optional

OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
DEFAULT_MODEL = os.environ.get("SMARTENT_MODEL", "qwen2.5-coder:1.5b")


def check_ollama_status(base_url: str = OLLAMA_BASE_URL) -> Dict[str, Any]:
    """
    Checks if local Ollama REST API server is online and queries installed models.
    """
    status = {"running": False, "models": [], "url": base_url}
    try:
        req = urllib.request.Request(f"{base_url}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=3) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                models = [m.get("name", "") for m in data.get("models", [])]
                status["running"] = True
                status["models"] = models
    except Exception as e:
        status["error"] = str(e)
    return status


def select_available_model(requested_model: Optional[str] = None) -> Tuple[str, bool, Dict[str, Any]]:
    """
    Checks Ollama status and resolves the target model (honoring SMARTENT_MODEL env var
    and auto-detecting installed coder models if the exact requested name is absent).
    """
    target = requested_model or os.environ.get("SMARTENT_MODEL", DEFAULT_MODEL)
    status = check_ollama_status()
    models = status.get("models", [])
    available = any(target in m for m in models)

    if not available and models:
        coder_models = [m for m in models if "coder" in m.lower()]
        target = coder_models[0] if coder_models else models[0]
        available = True

    return target, (status["running"] and available), status


def generate_code_ollama(
    prompt: str,
    system_prompt: str = "",
    model: str = DEFAULT_MODEL,
    base_url: str = OLLAMA_BASE_URL,
    timeout: int = 120,
    show_stream: bool = True,
    temperature: float = 0.25
) -> Tuple[str, bool, str]:
    """
    Queries local Ollama `/api/generate` REST endpoint with real-time streaming.
    Returns (raw_response_text, success_flag, status_message).
    """
    endpoint = f"{base_url}/api/generate"
    payload = {
        "model": model,
        "prompt": prompt,
        "system": system_prompt,
        "stream": True,
        "options": {
            "temperature": temperature,
            "top_p": 0.9
        }
    }
    
    try:
        data_bytes = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=data_bytes,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        
        response_chunks = []
        if show_stream:
            sys.stdout.write("           [LLM Stream] Generating tokens: ")
            sys.stdout.flush()

        with urllib.request.urlopen(req, timeout=timeout) as resp:
            for line in resp:
                if not line:
                    continue
                try:
                    chunk = json.loads(line.decode("utf-8"))
                    text = chunk.get("response", "")
                    response_chunks.append(text)
                    if show_stream:
                        sys.stdout.write(".")
                        sys.stdout.flush()
                    if chunk.get("done", False):
                        break
                except Exception:
                    pass

        if show_stream:
            sys.stdout.write(" [✓ Finished]\n")
            sys.stdout.flush()

        full_response = "".join(response_chunks)
        if full_response.strip():
            return full_response, True, f"Synthesized via local Ollama LLM ({model})"
        else:
            return "", False, "Ollama returned empty response stream"

    except urllib.error.URLError as e:
        if show_stream:
            sys.stdout.write(" [!] Timeout / Connection Error\n")
            sys.stdout.flush()
        return "", False, f"Connection Failed: {e.reason}"
    except Exception as e:
        if show_stream:
            sys.stdout.write(" [!] Error\n")
            sys.stdout.flush()
        return "", False, f"Error: {str(e)}"


def normalize_solidity_syntax(code: str) -> str:
    """
    Normalizes common syntax quirks produced by smaller LLMs (e.g. 1.5B/3B models):
    1. Injects modifier onlyManufacturer() if referenced in functions but not defined.
    2. Fixes illegal struct comparison (chips[...] ==/!= ChipIdentity({})) to (chips[...].currentOwner ==/!= address(0)).
    3. Injects custom errors if revert ErrorName() is called but error ErrorName() is not defined.
    4. Ensures enum State is defined outside struct ChipIdentity.
    """
    if not code:
        return code

    # 0. Strip hallucinated external imports & non-existent base inheritance (e.g. AccessControl)
    code = re.sub(r'^\s*import\s+[^;]+;\s*\n?', '', code, flags=re.MULTILINE)
    code = re.sub(r'(contract\s+\w+)\s+is\s+[^{]+\{', r'\1 {', code)

    # 1. Fix enum declared inside struct
    if "struct ChipIdentity" in code and "enum State" in code:
        struct_idx = code.find("struct ChipIdentity")
        enum_idx = code.find("enum State")
        if struct_idx != -1 and enum_idx != -1 and struct_idx < enum_idx:
            struct_end = code.find("}", struct_idx)
            if enum_idx < struct_end:
                enum_end = code.find("}", enum_idx)
                if enum_end != -1:
                    enum_decl = code[enum_idx:enum_end + 1]
                    code = code[:enum_idx] + "State state;" + code[enum_end + 1:]
                    code = code[:struct_idx] + enum_decl + "\n\n" + code[struct_idx:]

    # 2. Inject modifier onlyManufacturer if used but not declared
    if "onlyManufacturer" in code and "modifier onlyManufacturer" not in code:
        pos = code.find("constructor")
        if pos == -1:
            pos = code.find("function")
        if pos != -1:
            mod = "    modifier onlyManufacturer() {\n        if (msg.sender != manufacturer) revert UnauthorizedCaller();\n        _;\n    }\n\n"
            code = code[:pos] + mod + code[pos:]

    # 3. Fix invalid struct comparison & unary ! precedence quirks
    code = re.sub(r'chips\[([^\]]+)\]\s*==\s*ChipIdentity\s*\(\s*\{?\s*\}?\s*\)', r'chips[\1].currentOwner == address(0)', code)
    code = re.sub(r'chips\[([^\]]+)\]\s*!=\s*ChipIdentity\s*\(\s*\{?\s*\}?\s*\)', r'chips[\1].currentOwner != address(0)', code)
    code = re.sub(r'!chips\[([^\]]+)\]\.currentOwner\s*==\s*address\(0\)', r'chips[\1].currentOwner == address(0)', code)

    # 4. Ensure custom errors exist if reverted
    for err in ["UnauthorizedCaller", "InvalidHash", "ChipNotFound"]:
        if f"revert {err}()" in code and f"error {err}()" not in code:
            pos = code.find("constructor")
            if pos == -1:
                pos = code.find("function")
            if pos != -1:
                code = code[:pos] + f"    error {err}();\n" + code[pos:]

    # 5. Deduplicate manufacturer declaration & ensure it exists
    code = re.sub(r'address\s+public\s+manufacturer\s*=\s*msg\.sender\s*;', 'address public manufacturer;', code)
    mfg_matches = list(re.finditer(r'^[ \t]*address[ \t]+(?:public[ \t]+)?manufacturer[ \t]*;[ \t]*\n?', code, flags=re.MULTILINE))
    if len(mfg_matches) > 1:
        # Remove duplicates after the first one
        for m in reversed(mfg_matches[1:]):
            code = code[:m.start()] + code[m.end():]
    elif len(mfg_matches) == 0 and "manufacturer" in code:
        pos = code.find("{")
        if pos != -1:
            code = code[:pos + 1] + "\n    address public manufacturer;\n" + code[pos + 1:]

    return code


def extract_solidity_code(raw_llm_output: str) -> str:
    """
    Extracts raw Solidity source code from LLM output string using regex & brace balancing.
    Removes markdown backticks, conversational preamble, and postamble text.
    Applies syntax normalization for robust sandboxed compilation.
    """
    if not raw_llm_output:
        return ""
        
    extracted = ""
    # Pattern 1: Match ```solidity ... ``` code fence block
    fence_pattern = r"```(?:solidity)?\s*(pragma\s+solidity[\s\S]*?)```"
    match = re.search(fence_pattern, raw_llm_output, re.IGNORECASE)
    if match:
        extracted = match.group(1).strip()
    else:
        # Pattern 2: Extract from 'pragma solidity' down to balanced contract closing brace
        pragma_idx = raw_llm_output.find("pragma solidity")
        if pragma_idx != -1:
            code_sub = raw_llm_output[pragma_idx:]
            end_fence_idx = code_sub.find("```")
            if end_fence_idx != -1:
                code_sub = code_sub[:end_fence_idx]
                
            contract_idx = code_sub.find("contract")
            if contract_idx != -1:
                first_brace = code_sub.find("{", contract_idx)
                if first_brace != -1:
                    open_count = 0
                    last_brace = -1
                    for idx in range(first_brace, len(code_sub)):
                        if code_sub[idx] == "{":
                            open_count += 1
                        elif code_sub[idx] == "}":
                            open_count -= 1
                            if open_count == 0:
                                last_brace = idx
                                break
                    if last_brace != -1:
                        extracted = code_sub[:last_brace + 1].strip()
            if not extracted:
                extracted = code_sub.strip()
        else:
            extracted = raw_llm_output.strip()

    return normalize_solidity_syntax(extracted)


if __name__ == "__main__":
    print("=" * 65)
    print(" SmartEnt Core - Streaming Ollama Client & Sanitizer Test ")
    print("=" * 65)
    
    status = check_ollama_status()
    print(f"Ollama Endpoint: {status['url']}")
    print(f"Server Running:  {status['running']}")
    print(f"Installed Models ({len(status['models'])}): {status['models']}")
    
    sample_llm_output = """Here is your smart contract:
```solidity
pragma solidity ^0.8.20;

contract SimpleTest {
    uint256 public value;
}
```
Hope this helps!"""
    
    clean_code = extract_solidity_code(sample_llm_output)
    print("\n--- Regex Extracted Code ---")
    print(clean_code)
    print("=" * 65)
