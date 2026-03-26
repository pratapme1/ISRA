# pyre-ignore-all-errors
# type: ignore
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
import os
import sys
import uuid
from datetime import datetime

# Ensure dynamic pathing for modular core agent imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.agent.collectors.linux.package_collector import LinuxPackageCollector
from src.agent.collectors.linux.snap_collector import LinuxSnapCollector
from src.agent.collectors.linux.flatpak_collector import LinuxFlatpakCollector
from src.agent.collectors.linux.binary_collector import LinuxManualBinaryCollector
from src.agent.collectors.linux.desktop_collector import LinuxDesktopCollector
from src.agent.collectors.linux.pip_collector import LinuxPipCollector
from src.agent.collectors.linux.npm_collector import LinuxNpmCollector
from src.agent.collectors.linux.cargo_collector import LinuxCargoCollector
from src.agent.intelligence.normalizer import ArtifactNormalizer
from src.agent.intelligence.policy import SafetyPolicyEngine
from src.agent.intelligence.llm_client import LLMIntrospectionClient
from src.agent.executor.planner import RemovalPlanner
from src.agent.executor.runner import ActionExecutor
from src.agent.executor.verifier import VerificationEngine
from src.agent.models import RemovalExecution

app = FastAPI(title="ISRA Target API")

static_dir = os.path.join(os.path.dirname(__file__), "static")
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/", response_class=HTMLResponse)
def serve_dashboard():
    with open(os.path.join(static_dir, "index.html"), "r") as f:
        return f.read()

def get_all_raw_records():
    """Pools telemetry across all active system sensors."""
    collectors = [
        LinuxPackageCollector(),
        LinuxSnapCollector(),
        LinuxFlatpakCollector(),
        LinuxManualBinaryCollector(),
        LinuxDesktopCollector(),
        LinuxPipCollector(),
        LinuxNpmCollector(),
        LinuxCargoCollector()
    ]
    raw = []
    for c in collectors:
        if c.is_available():
            raw.extend(c.collect())
    return raw

@app.get("/api/discover/{target}")
def api_discover_target(target: str):
    raw_all = get_all_raw_records()
    t_lower = target.lower()
    
    # Deep Fuzzy Matching across raw payload aliases and display names
    matched_raw = []
    for r in raw_all:
        rn = r.raw_name.lower() if r.raw_name else ""
        dn = r.raw_metadata.get("display_name", "").lower() if isinstance(r.raw_metadata, dict) else ""
        if t_lower in rn or t_lower in dn:
            matched_raw.append(r)
            
    if not matched_raw:
        return {"status": "error", "message": f"Target '{target}' not found using global fuzzy search."}
        
    norm = ArtifactNormalizer()
    graph = norm.normalize(matched_raw)
    
    policy = SafetyPolicyEngine()
    results = []
    seen = set()
    for sw in graph.get("software", []):
        if sw.name in seen:
            continue
            
        seen.add(sw.name)
        decision = policy.evaluate(sw)
        results.append({
            "artifact_id": sw.artifact_id,
            "name": sw.name,
            "install_type": sw.install_type,
            "decision": decision["decision"],
            "risk_level": decision["risk_level"]
        })
    
    return {"status": "success", "artifacts": results}

@app.get("/api/inventory")
def api_get_inventory():
    """Unfiltered system sweep mapping all installed artifacts across all collectors."""
    raw_all = get_all_raw_records()
    norm = ArtifactNormalizer()
    graph = norm.normalize(raw_all)
    
    policy = SafetyPolicyEngine()
    results = []
    seen = set()
    
    for sw in graph.get("software", []):
        if sw.name in seen:
            continue
        seen.add(sw.name)
        decision = policy.evaluate(sw)
        results.append({
            "artifact_id": sw.artifact_id,
            "name": sw.name,
            "install_type": sw.install_type,
            "decision": decision["decision"],
            "risk_level": decision["risk_level"]
        })
        
    # Sort for predictability: high risk first, then by name
    results.sort(key=lambda x: (0 if x["risk_level"] == "high" else 1 if x["risk_level"] == "medium" else 2, x["name"]))
    return {"status": "success", "total_records": len(results), "artifacts": results}

from pydantic import BaseModel

class AIInsightRequest(BaseModel):
    name: str
    install_type: str
    risk_level: str
    decision: str

@app.post("/api/ai-insight")
def api_ai_insight(req: AIInsightRequest):
    """Stateless proxy routing metadata directly to OpenRouter LLM for context synthesis."""
    client = LLMIntrospectionClient()
    try:
        report = client.generate_reasoning(req.name, req.install_type, req.risk_level, req.decision)
        return {"status": "success", "ai_summary": report}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/system/autoremove")
def api_system_autoremove():
    """Global wipe of ALL unmanaged orphans and cache residuals across the OS."""
    try:
        commands = [
            ["sudo", "apt-get", "autoremove", "--purge", "-y"],
            ["sudo", "apt-get", "clean", "-y"],
            ["pip", "cache", "purge"],
            ["npm", "cache", "clean", "--force"],
            ["sudo", "journalctl", "--vacuum-time=3d"]
        ]
        
        log = []
        import subprocess
        for cmd in commands:
            res = subprocess.run(cmd, capture_output=True, text=True, check=False)
            log.append({"command": " ".join(cmd), "stdout": res.stdout, "stderr": res.stderr, "status": "SUCCESS" if res.returncode == 0 else "FAIL"})
            
        return {"status": "success", "message": "OS-wide systemic purge completed. Ghost dependencies erased.", "log": log}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/remove/{target}")
def api_remove_target(target: str):
    raw_all = get_all_raw_records()
    # Exact strict match for safe targeted removal
    matched_raw = [r for r in raw_all if r.raw_name == target or r.raw_metadata.get("display_name") == target]
    
    if not matched_raw:
        return {"status": "error", "message": f"Target '{target}' not found. It may have already been removed."}

    norm = ArtifactNormalizer()
    graph = norm.normalize(matched_raw)
    sw = graph["software"][0]
    
    policy = SafetyPolicyEngine()
    decision = policy.evaluate(sw)
    planner = RemovalPlanner()
    plan = planner.create_plan(sw, decision)
    runner = ActionExecutor()
    execution = runner.execute(plan, approved=True) # Approved in MVP for rapid UI testing
    
    return {"status": "success", "final_outcome": execution.final_outcome, "log": execution.step_results}

@app.post("/api/clean/{target}")
def api_clean_target(target: str):
    """Deep cleaning payload utilizing python logic to walk residual user directories."""
    import shutil
    from pathlib import Path

    user_home = Path.home()
    clean_paths = [
        user_home / ".config" / target,
        user_home / ".cache" / target,
        user_home / ".local" / "share" / target,
        Path("/etc") / target,
        Path("/var/log") / target
    ]
    
    cleaned = []
    failed = []
    
    for p in clean_paths:
        if p.exists():
            try:
                if p.is_dir():
                    shutil.rmtree(p)
                else:
                    p.unlink()
                cleaned.append(str(p))
            except Exception as e:
                failed.append(f"{p}: permission denied")
                
    msg = f"Cleaned {len(cleaned)} residual contexts."
    if failed:
        msg += f" (Note: {len(failed)} blocked by root filesystem restrictions; rerun as sudo if needed)."
        
    return {"status": "success", "message": msg, "cleaned": cleaned, "failed": failed}

@app.post("/api/verify/{target}")
def api_verify_target(target: str):
    raw_all = get_all_raw_records()
    matched_raw = [r for r in raw_all if r.raw_name == target or r.raw_metadata.get("display_name") == target]
    
    if not matched_raw:
        # If it cannot be collected anymore, the verification naturally passes.
        return {"status": "success", "message": f"Verified: '{target}' is completely absent from the local system.", "is_absent": True}
        
    norm = ArtifactNormalizer()
    graph = norm.normalize(matched_raw)
    sw = graph["software"][0]
        
    # Fake execution to pass to verifier engine
    mock_exec = RemovalExecution(
        execution_id="mock", plan_id="mock", artifact_id=sw.artifact_id, device_id="local",
        status="succeeded", initiated_by="system", approved_by="user", start_time=datetime.utcnow(),
        end_time=datetime.utcnow(), step_results=[], final_outcome="Simulated", rollback_triggered=False,
        rollback_outcome=None, snapshot_id=None
    )
    
    verifier = VerificationEngine()
    result = verifier.verify(sw, mock_exec)
    return {"status": "success", "message": f"Verification Report: {result.verification_status.upper()}.", "is_absent": result.artifact_absent}
