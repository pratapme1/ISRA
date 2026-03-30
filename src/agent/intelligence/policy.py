import re

from src.agent.models import SoftwareArtifact # type: ignore

class SafetyPolicyEngine:
    """Evaluates artifact contexts to determine safety thresholds and removal logic according to ISRA spec."""

    def __init__(self):
        # A hardcoded set of protected OS abstractions that should NEVER be touched autonomously
        self.protected_keywords = [
            "ssh", "systemd", "kernel", "libc", "dbus", "sudo", "pam", "bash",
            "grub", "apt", "dpkg", "snapd", "python", "network", "gnome", "x11"
        ]

    def _matches_protected(self, normalized_name: str, kw: str) -> bool:
        """Word-boundary match — prevents 'python' from matching 'pythonlib' or 'cryptography'."""
        pattern = r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])"
        return bool(re.search(pattern, normalized_name))

    def evaluate(self, artifact: SoftwareArtifact) -> dict:
        """Assigns an ISRA spec risk level (0-4) mapping and action decision."""

        # 1. Evaluate explicit protection rules
        if artifact.normalized_name:
            for kw in self.protected_keywords:
                if self._matches_protected(artifact.normalized_name, kw):
                    return {
                        "approval_status": "protected",
                        "removability_status": "not_removable",
                        "decision": "block_action",
                        "risk_level": "critical",
                        "reasoning_chain": [f"Matches protected OS keyword constraint: {kw}"]
                    }

        # 2. Operator-initiated package removals are allowed without a second approval step.
        if artifact.install_type in ["apt_package", "rpm_package", "pacman_package", "snap_package", "flatpak_app"]:
            return {
                "approval_status": "operator_initiated",
                "removability_status": "removable_safe",
                "decision": "allow",
                "risk_level": "medium",
                "reasoning_chain": [f"Official '{artifact.install_type}' installations are removable once explicitly queued by an operator."]
            }
            
        # 3. Level 2 Auto Low-Risk: Standalone unmanaged blobs
        if artifact.install_type in ["portable_binary", "remnant"]:
             return {
                "approval_status": "unknown",
                "removability_status": "removable_safe",
                "decision": "allow",
                "risk_level": "low",
                "reasoning_chain": ["Unmanaged local binaries and remnants are classified as auto-safe for remediation (Level 2)."]
            }

        # Default Fallback (Level 0 / Review)
        return {
            "approval_status": "unknown",
            "removability_status": "insufficient_confidence",
            "decision": "escalate_for_review",
            "risk_level": "unknown",
            "reasoning_chain": ["Artifact semantics do not match any explicit internal policy rule."]
        }
