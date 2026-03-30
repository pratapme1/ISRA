import uuid
import shutil
from datetime import datetime
from src.agent.models import SoftwareArtifact, RemovalPlan, RemovalStep # type: ignore # type: ignore

class RemovalPlanner:
    """Takes a Software Package and outputs an execution plan representing the shell commands required to delete it."""

    def _rpm_removal_command(self):
        for command, args in (
            ("dnf", ["remove", "-y"]),
            ("yum", ["remove", "-y"]),
            ("zypper", ["remove", "-y"]),
            ("rpm", ["-e"]),
        ):
            if shutil.which(command):
                return command, args
        return "rpm", ["-e"]
    
    def create_plan(self, artifact: SoftwareArtifact, policy_decision: dict) -> RemovalPlan:
        steps = []
        
        # 1. Core Removal Steps based on Install Taxonomy
        if artifact.install_type == "apt_package":
            steps.append(RemovalStep(
                step_id=str(uuid.uuid4()),
                step_type="run_package_remove",
                command="apt-get",
                args=["purge", "--autoremove", "-y", artifact.name],
                target_path=None,
                expected_exit_code=0,
                timeout_seconds=300,
                on_failure="abort",
                requires_sudo=True,
                is_reversible=False
            ))
        elif artifact.install_type == "rpm_package":
            command, args = self._rpm_removal_command()
            steps.append(RemovalStep(
                step_id=str(uuid.uuid4()),
                step_type="run_package_remove",
                command=command,
                args=args + [artifact.name],
                target_path=None,
                expected_exit_code=0,
                timeout_seconds=300,
                on_failure="abort",
                requires_sudo=True,
                is_reversible=False
            ))
        elif artifact.install_type == "pacman_package":
            steps.append(RemovalStep(
                step_id=str(uuid.uuid4()),
                step_type="run_package_remove",
                command="pacman",
                args=["-Rns", "--noconfirm", artifact.name],
                target_path=None,
                expected_exit_code=0,
                timeout_seconds=300,
                on_failure="abort",
                requires_sudo=True,
                is_reversible=False
            ))
        elif artifact.install_type == "flatpak_app":
            steps.append(RemovalStep(
                step_id=str(uuid.uuid4()),
                step_type="run_package_remove",
                command="flatpak",
                args=["uninstall", "-y", artifact.name],
                target_path=None,
                expected_exit_code=0,
                timeout_seconds=300,
                on_failure="abort",
                requires_sudo=False,
                is_reversible=False
            ))
        elif artifact.install_type == "snap_package":
            steps.append(RemovalStep(
                step_id=str(uuid.uuid4()),
                step_type="run_package_remove",
                command="snap",
                args=["remove", artifact.name],
                target_path=None,
                expected_exit_code=0,
                timeout_seconds=300,
                on_failure="abort",
                requires_sudo=True,
                is_reversible=False
            ))
        elif artifact.install_type == "portable_binary":
             if artifact.primary_path:
                 requires_sudo = not artifact.primary_path.startswith("/home/")
                 steps.append(RemovalStep(
                    step_id=str(uuid.uuid4()),
                    step_type="delete_file",
                    command="rm",
                    args=["-f", artifact.primary_path],
                    target_path=artifact.primary_path,
                    expected_exit_code=0,
                    timeout_seconds=30,
                    on_failure="abort",
                    requires_sudo=requires_sudo,
                    is_reversible=False
                ))
        elif artifact.install_type == "desktop_gui_app":
             if artifact.primary_path:
                 steps.append(RemovalStep(
                    step_id=str(uuid.uuid4()),
                    step_type="delete_desktop_entry",
                    command="rm",
                    args=["-f", artifact.primary_path],
                    target_path=artifact.primary_path,
                    expected_exit_code=0,
                    timeout_seconds=10,
                    on_failure="abort",
                    requires_sudo=False, # Often in ~/.local/share/, so don't strict-fail if not sudo
                    is_reversible=False
                ))
        elif artifact.install_type == "pip_package":
             steps.append(RemovalStep(
                step_id=str(uuid.uuid4()),
                step_type="run_package_remove",
                command="pip",
                args=["uninstall", "-y", artifact.name],
                target_path=None,
                expected_exit_code=0,
                timeout_seconds=60,
                on_failure="abort",
                requires_sudo=False,
                is_reversible=False
            ))
        elif artifact.install_type == "npm_package":
             steps.append(RemovalStep(
                step_id=str(uuid.uuid4()),
                step_type="run_package_remove",
                command="npm",
                args=["uninstall", "-g", artifact.name],
                target_path=None,
                expected_exit_code=0,
                timeout_seconds=60,
                on_failure="abort",
                requires_sudo=True, # global npm modules usually require root
                is_reversible=False
            ))
        elif artifact.install_type == "cargo_package":
             steps.append(RemovalStep(
                step_id=str(uuid.uuid4()),
                step_type="run_package_remove",
                command="cargo",
                args=["uninstall", artifact.name],
                target_path=None,
                expected_exit_code=0,
                timeout_seconds=60,
                on_failure="abort",
                requires_sudo=False,
                is_reversible=False
            ))

        verification = ["verify_path_removed", "verify_process_dead"]

        plan = RemovalPlan(
            plan_id=str(uuid.uuid4()),
            artifact_id=artifact.artifact_id,
            plan_type=artifact.install_type,
            steps=steps,
            risk_level=policy_decision.get("risk_level", "unknown"),
            requires_approval=(policy_decision.get("decision") == "requires_approval"),
            approval_level=2 if policy_decision.get("decision") == "requires_approval" else 0,
            rollback_available=False,
            rollback_steps=[],
            verification_checks=verification,
            pre_flight_checks=["check_sudo", "check_disk_space"],
            estimated_duration_seconds=120,
            created_at=datetime.utcnow()
        )
        return plan
