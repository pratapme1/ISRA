import os
import subprocess
import uuid
from datetime import datetime
from src.agent.models import SoftwareArtifact, RemovalExecution, VerificationResult # type: ignore # type: ignore

class VerificationEngine:
    """Post-flight verifier to ensure ActionExecutor successfully purged artifacts."""

    def _package_absent(self, artifact: SoftwareArtifact) -> tuple[bool, str | None]:
        if artifact.install_type == "apt_package":
            try:
                result = subprocess.run(
                    ["dpkg-query", "-W", "-f=${db:Status-Status}", artifact.name],
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=15,
                )
            except Exception:
                return False, None

            if result.returncode != 0:
                return True, None

            dpkg_state = result.stdout.strip().lower() or None
            return dpkg_state != "installed", dpkg_state

        checks = {
            "rpm_package": ["rpm", "-q", artifact.name],
            "pacman_package": ["pacman", "-Q", artifact.name],
            "snap_package": ["snap", "list", artifact.name],
            "flatpak_app": ["flatpak", "info", artifact.name],
            "pip_package": ["pip", "show", artifact.name],
            "npm_package": ["npm", "list", "-g", artifact.name, "--depth=0"],
        }

        command = checks.get(artifact.install_type)
        if not command:
            return True, None

        try:
            result = subprocess.run(command, capture_output=True, text=True, check=False, timeout=15)
        except Exception:
            return False, None

        return result.returncode != 0, None
    
    def verify(self, artifact: SoftwareArtifact, execution: RemovalExecution) -> VerificationResult:
        residuals = []
        is_absent = True
        package_state = None
        notes = "Basic MVP path validation completed."
        status = "passed"
        
        if artifact.install_type in {
            "apt_package",
            "rpm_package",
            "pacman_package",
            "snap_package",
            "flatpak_app",
            "pip_package",
            "npm_package",
        }:
            is_absent, package_state = self._package_absent(artifact)
        elif artifact.primary_path:
            if os.path.exists(artifact.primary_path):
                residuals.append(artifact.primary_path)
                is_absent = False
                
        if is_absent and artifact.install_type == "apt_package" and package_state == "config-files":
            status = "passed_with_residuals"
            residuals.append("dpkg-status:config-files")
            notes = "Package binaries were removed. Debian reports residual configuration files only."
        elif is_absent:
            status = "passed"
            notes = "Verification confirmed that the target is no longer installed."
        elif execution.status == "succeeded":
            status = "requires_manual_followup"
            notes = "Removal command finished, but verification still found the target present."
        else:
            status = "failed"
            notes = "Removal command or verification reported that the target is still present."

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
            notes=notes,
        )
        return result
