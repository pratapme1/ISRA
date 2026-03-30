import os
import subprocess
import uuid
from datetime import datetime
from src.agent.models import SoftwareArtifact, RemovalExecution, VerificationResult # type: ignore # type: ignore

class VerificationEngine:
    """Post-flight verifier to ensure ActionExecutor successfully purged artifacts."""

    def _package_absent(self, artifact: SoftwareArtifact) -> bool:
        checks = {
            "apt_package": ["dpkg-query", "-W", "-f=${Status}", artifact.name],
            "rpm_package": ["rpm", "-q", artifact.name],
            "pacman_package": ["pacman", "-Q", artifact.name],
            "snap_package": ["snap", "list", artifact.name],
            "flatpak_app": ["flatpak", "info", artifact.name],
            "pip_package": ["pip", "show", artifact.name],
            "npm_package": ["npm", "list", "-g", artifact.name, "--depth=0"],
        }

        command = checks.get(artifact.install_type)
        if not command:
            return True

        try:
            result = subprocess.run(command, capture_output=True, text=True, check=False, timeout=15)
        except Exception:
            return False

        return result.returncode != 0
    
    def verify(self, artifact: SoftwareArtifact, execution: RemovalExecution) -> VerificationResult:
        residuals = []
        is_absent = True
        
        if artifact.install_type in {
            "apt_package",
            "rpm_package",
            "pacman_package",
            "snap_package",
            "flatpak_app",
            "pip_package",
            "npm_package",
        }:
            is_absent = self._package_absent(artifact)
        elif artifact.primary_path:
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
