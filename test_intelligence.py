import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__))))

from src.agent.collectors.linux.package_collector import LinuxPackageCollector # type: ignore
from src.agent.collectors.linux.services_collector import LinuxServicesCollector # type: ignore
from src.agent.intelligence.normalizer import ArtifactNormalizer # type: ignore
from src.agent.intelligence.mapper import RelationshipMapper # type: ignore
from src.agent.intelligence.policy import SafetyPolicyEngine # type: ignore

def test_intelligence():
    print("=== ISRA Intelligence Layer Diagnostic ===")
    
    # 1. Collect
    print("[1] Collecting raw data from Packages and Services...")
    pkg_col = LinuxPackageCollector()
    svc_col = LinuxServicesCollector()
    
    raw_pkgs = []
    if pkg_col.is_available():
        # Grab all but let's see how fast it maps
        raw_pkgs = pkg_col.collect()
        
    raw_svcs = []
    if svc_col.is_available():
        raw_svcs = svc_col.collect()
        
    print(f"    -> Pulled {len(raw_pkgs)} packages and {len(raw_svcs)} services.")
    
    # 2. Normalize
    print("[2] Normalizing records into Artifact Graph...")
    norm = ArtifactNormalizer()
    graph = norm.normalize(raw_pkgs + raw_svcs)
    software = graph["software"]
    services = graph["services"]
    print(f"    -> Generated {len(software)} SoftwareArtifacts and {len(services)} ServiceArtifacts.")
    
    # 3. Map
    print("[3] Mapping Relationships...")
    mapper = RelationshipMapper()
    rels = mapper.map_relationships(software, services, [])
    print(f"    -> Discovered {len(rels)} relational mapped edges between services and owning packages.")
    
    # 4. Policy
    print("[4] Executing Safety Policy Engine...")
    policy = SafetyPolicyEngine()
    
    safe_count = 0
    protected_count = 0
    requires_approval_count = 0
    
    for sw in software:
        decision = policy.evaluate(sw)
        if decision["approval_status"] == "protected":
            protected_count += 1
        elif decision["decision"] == "requires_approval":
            requires_approval_count += 1
        else:
            safe_count += 1
            
    print(f"    -> Protected (DO NOT EXECUTED):  {protected_count}")
    print(f"    -> Requires User Approval:       {requires_approval_count}")
    print(f"    -> Auto-Safe Status:             {safe_count}")
    print("==========================================")

if __name__ == "__main__":
    test_intelligence()
