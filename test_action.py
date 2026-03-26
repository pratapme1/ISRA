import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__))))

from src.agent.collectors.linux.package_collector import LinuxPackageCollector # type: ignore
from src.agent.intelligence.normalizer import ArtifactNormalizer # type: ignore
from src.agent.intelligence.policy import SafetyPolicyEngine # type: ignore
from src.agent.executor.planner import RemovalPlanner # type: ignore
from src.agent.executor.runner import ActionExecutor # type: ignore
from src.agent.executor.verifier import VerificationEngine # type: ignore # type: ignore

def test_e2e():
    print("=== ISRA Action Layer Diagnostic ===")
    
    # Fake a discovery for demonstration
    col = LinuxPackageCollector()
    raw = col.collect()[:1]  # Grab exactly 1 package
    
    if not raw:
        print("[-] No packages found to test.")
        return
        
    print(f"[*] Simulating Action Pipeline against: {raw[0].raw_name}")
    
    # 1. Normalize
    norm = ArtifactNormalizer()
    graph = norm.normalize(raw)
    software = graph["software"][0]
    print(f"    -> Normalized as ID {software.artifact_id[:8]}... (Type: {software.install_type})")
    
    # 2. Policy Check
    policy = SafetyPolicyEngine()
    decision = policy.evaluate(software)
    print(f"    -> Policy Engine Decision: {decision['decision']} (Risk: {decision['risk_level']})")
    
    # 3. Plan
    planner = RemovalPlanner()
    plan = planner.create_plan(software, decision)
    print(f"    -> Planner generated {len(plan.steps)} removal steps.")
    for step in plan.steps:
        print(f"       cmd: {step.command} {' '.join(step.args)}")
        
    # 4. Execute
    runner = ActionExecutor()
    # Mocking user approval to True for test
    execution = runner.execute(plan, approved=True)
    print(f"    -> Executor Outcome: [{execution.status.upper()}] {execution.final_outcome}")
    for res in execution.step_results:
        print(f"       $ {res['command']}")
        print(f"       > {res['stdout']}")
        
    # 5. Verify
    verifier = VerificationEngine()
    result = verifier.verify(software, execution)
    print(f"    -> Verification Engine Outcome: [{result.verification_status.upper()}] Artifact Absent? {result.artifact_absent}")
    print("====================================")


if __name__ == "__main__":
    test_e2e()
