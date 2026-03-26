import os
import uuid
from datetime import datetime
from src.agent.models import SoftwareArtifact, RemovalExecution, VerificationResult # type: ignore # type: ignore

class VerificationEngine:
    """Post-flight verifier to ensure ActionExecutor successfully purged artifacts."""
    
    def verify(self, artifact: SoftwareArtifact, execution: RemovalExecution) -> VerificationResult:
        residuals = []
        is_absent = True
        
        # Verify primary target removal
        if artifact.primary_path:
            if os.path.exists(artifact.primary_path):
                residuals.append(artifact.primary_path)
                is_absent = False
                
        # Determine status
        status = "passed" if is_absent else "failed"
        if not is_absent and execution.status == "succeeded":
            status = "requires_manual_followup"

        result = VerificationResult(
            verification_id=str(uuid.uuid4()),
            artifact_id=artifact.artifact_id,
            execution_id=execution.execution_id,
            artifact_absent=is_absent,
            service_removed=None,
            persistence_removed=None,
            process_not_running=None,
            no_relaunch_detected=None,
            residuals_found=residuals,
            verification_status=status,
            verified_at=datetime.utcnow(),
            notes="Basic MVP path validation completed."
        )
        return result
