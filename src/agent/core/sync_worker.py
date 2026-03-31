import json
import logging
import os
import socket
import threading
import time
import uuid
from datetime import datetime

import requests


_WORKER_REGISTRY = {}
_WORKER_REGISTRY_LOCK = threading.Lock()


class ControlPlaneSyncWorker:
    """Background worker that syncs edge state with the control-plane API."""

    def __init__(self):
        self.control_plane_url = os.environ.get("CONTROL_PLANE_URL", "http://127.0.0.1:8000").rstrip("/")
        self.agent_key = os.environ.get("ISRA_AGENT_SHARED_KEY", "dev-agent-key")
        self.hostname = socket.gethostname()
        self.machine_id_file = os.environ.get("ISRA_MACHINE_ID_FILE", "/opt/isra/machine_id")
        self.sync_interval_seconds = max(15, int(os.environ.get("ISRA_SYNC_INTERVAL_SECONDS", "300")))
        self.task_poll_seconds = max(2, int(os.environ.get("ISRA_TASK_POLL_SECONDS", "2")))
        self.machine_id = self._get_or_create_machine_id()
        self.logger = logging.getLogger("ISRA-Sync")
        self.sync_requested = threading.Event()
        self.sync_requested.set()
        self.sync_lock = threading.Lock()
        self.last_sync_started_at = None
        self.last_sync_completed_at = None
        self.last_sync_status = "idle"
        self.last_sync_artifact_count = 0
        self.last_sync_error = None
        self.last_sync_requested_at = datetime.utcnow().isoformat()
        self.last_remote_refresh_requested_at = None

    def _get_or_create_machine_id(self):
        # Priority chain: configured path → legacy install path → XDG_DATA_HOME → home dir → in-memory
        configured_path = self.machine_id_file
        candidates = [configured_path]
        legacy_path = "/opt/isra/machine_id"
        if legacy_path not in candidates:
            candidates.append(legacy_path)
        candidates.extend(
            [
                os.path.join(
                    os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")),
                    "isra", "machine_id",
                ),
                os.path.join(os.path.expanduser("~"), ".isra_machine_id"),
            ]
        )
        # Read from the first existing path
        for path in candidates:
            if path and os.path.exists(path):
                try:
                    with open(path, "r", encoding="utf-8") as fh:
                        content = fh.read().strip()
                    if content:
                        if configured_path and configured_path != path:
                            try:
                                parent = os.path.dirname(configured_path)
                                if parent:
                                    os.makedirs(parent, exist_ok=True)
                                with open(configured_path, "w", encoding="utf-8") as fh:
                                    fh.write(content)
                                self.machine_id_file = configured_path
                            except Exception:
                                self.machine_id_file = path
                        else:
                            self.machine_id_file = path
                        return content
                except Exception:
                    continue

        # Create a new ID and persist to the first writable path
        new_id = str(uuid.uuid4())
        for path in candidates:
            if not path:
                continue
            try:
                parent = os.path.dirname(path)
                if parent:
                    os.makedirs(parent, exist_ok=True)
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(new_id)
                self.machine_id_file = path
                return new_id
            except Exception:
                continue

        # Last resort: in-memory only — agent will re-register after each restart
        _tmp_logger = logging.getLogger("ISRA-Sync")
        _tmp_logger.warning(
            "Could not persist machine_id to any candidate path %s. "
            "Agent will re-register on each restart.", candidates,
        )
        self.machine_id_file = ""
        return new_id

    def _headers(self):
        return {
            "Content-Type": "application/json",
            "X-ISRA-Agent-Key": self.agent_key,
        }

    def _safe_request(self, method, path, max_retries=5, initial_backoff=5, **kwargs):
        retries = 0
        while retries < max_retries:
            try:
                request_timeout = kwargs.pop("timeout", 30)
                response = requests.request(
                    method=method,
                    url=f"{self.control_plane_url}{path}",
                    headers=self._headers(),
                    timeout=request_timeout,
                    **kwargs,
                )
                if response.status_code in [502, 503, 504]:
                    print(f"[SYNC] Control plane error {response.status_code}, retrying...")
                else:
                    return response
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as error:
                print(f"[SYNC] Connection error: {error}. Retrying in {initial_backoff * (2 ** retries)}s...")

            time.sleep(initial_backoff * (2 ** retries))
            retries += 1
        return None

    def _build_snapshot(self):
        from src.agent.core.scanner import get_all_raw_records
        from src.agent.intelligence.inventory import build_inventory_snapshot

        raw = get_all_raw_records()
        return build_inventory_snapshot(raw, include_components=True)

    def _emit_task_event(self, task_id, lease_token, event_type, payload=None):
        body = {
            "lease_token": lease_token,
            "event_type": event_type,
            "payload": payload or {},
        }
        self._safe_request(
            "POST",
            f"/api/control/agent/tasks/{task_id}/events",
            timeout=30,
            json=body,
        )

    def _complete_task(self, task_id, lease_token, status, log_output, result_summary):
        body = {
            "lease_token": lease_token,
            "status": status,
            "log_output": log_output,
            "result_summary": result_summary,
        }

        while True:
            response = self._safe_request(
                "POST",
                f"/api/control/agent/tasks/{task_id}/complete",
                timeout=30,
                json=body,
            )
            if response and response.status_code == 200:
                return True
            if response is not None and response.status_code == 409:
                print(f"[SYNC] Task completion rejected for {task_id}; lease is no longer valid.")
                return False

            print(f"[SYNC] Task completion for {task_id} was not acknowledged; retrying in 5s...")
            time.sleep(5)

    def _send_heartbeat(self, **extra_fields):
        payload = {
            "id": self.machine_id,
            "hostname": self.hostname,
            "os_info": "Linux x86_64",
            "status": "online",
            "sync_interval_seconds": self.sync_interval_seconds,
        }
        payload.update({key: value for key, value in extra_fields.items() if value is not None})
        response = self._safe_request("POST", "/api/control/agent/heartbeat", json=payload)
        if not response or response.status_code != 200:
            return None
        try:
            return response.json()
        except ValueError:
            return {"status": "ok"}

    def _register_endpoint(self):
        return bool(self._send_heartbeat())

    def _poll_remote_refresh_request(self):
        heartbeat = self._send_heartbeat()
        if not heartbeat:
            return

        requested_at = heartbeat.get("last_sync_requested_at")
        if not requested_at or not heartbeat.get("inventory_refresh_pending"):
            return
        if self.last_remote_refresh_requested_at and str(requested_at) <= self.last_remote_refresh_requested_at:
            return

        self.last_remote_refresh_requested_at = str(requested_at)
        print(f"[SYNC] Remote inventory refresh requested at {requested_at}.")
        self.request_inventory_sync()

    def request_inventory_sync(self):
        self.last_sync_requested_at = datetime.utcnow().isoformat()
        self.sync_requested.set()

    def snapshot_status(self):
        return {
            "endpoint_id": self.machine_id,
            "hostname": self.hostname,
            "in_progress": self.sync_lock.locked(),
            "last_sync_started_at": self.last_sync_started_at,
            "last_sync_completed_at": self.last_sync_completed_at,
            "last_sync_status": self.last_sync_status,
            "last_sync_artifact_count": self.last_sync_artifact_count,
            "last_sync_error": self.last_sync_error,
            "last_sync_requested_at": self.last_sync_requested_at,
            "sync_interval_seconds": self.sync_interval_seconds,
        }

    def sync_inventory_once(self):
        if not self.sync_lock.acquire(blocking=False):
            print("[SYNC] Inventory sync already in progress; coalescing request.")
            return

        if not self._register_endpoint():
            print("[SYNC] Endpoint registration failed; skipping telemetry sync.")
            self.sync_lock.release()
            return

        try:
            self.last_sync_started_at = datetime.utcnow().isoformat()
            self.last_sync_status = "running"
            self.last_sync_error = None
            self._send_heartbeat(
                last_sync_started_at=self.last_sync_started_at,
                last_sync_status=self.last_sync_status,
                last_sync_error=None,
            )
            print(f"[SYNC] Starting inventory scan for endpoint {self.machine_id}...")
            artifacts = self._build_snapshot()
            self.last_sync_artifact_count = len(artifacts)
            print(f"[SYNC] Prepared {len(artifacts)} inventory artifacts.")
            response = self._safe_request(
                "POST",
                "/api/control/agent/inventory",
                timeout=300,
                json={"endpoint_id": self.machine_id, "artifacts": artifacts},
            )
            if response and response.status_code == 200:
                self.last_sync_status = "succeeded"
                print(f"[SYNC] Inventory sync complete: {response.json()}")
            else:
                self.last_sync_status = "failed"
                self.last_sync_error = "Inventory sync failed."
                print("[SYNC] Inventory sync failed.")
            self.last_sync_completed_at = datetime.utcnow().isoformat()
            self._send_heartbeat(
                last_sync_completed_at=self.last_sync_completed_at,
                last_sync_status=self.last_sync_status,
                last_sync_artifact_count=self.last_sync_artifact_count,
                last_sync_error=self.last_sync_error,
            )
        except Exception as error:
            self.last_sync_status = "failed"
            self.last_sync_error = str(error)
            self.last_sync_completed_at = datetime.utcnow().isoformat()
            self._send_heartbeat(
                last_sync_completed_at=self.last_sync_completed_at,
                last_sync_status=self.last_sync_status,
                last_sync_artifact_count=self.last_sync_artifact_count,
                last_sync_error=self.last_sync_error,
            )
            raise
        finally:
            self.sync_lock.release()

    def sync_telemetry_loop(self):
        while True:
            try:
                self.sync_requested.wait(timeout=self.sync_interval_seconds)
                self.sync_requested.clear()
                self.sync_inventory_once()
                print(f"[SYNC] Heartbeat complete. Next scheduled sync in {self.sync_interval_seconds} seconds.")
            except Exception as error:
                print(f"[SYNC] Telemetry Sync Error: {error}")
                time.sleep(60)

    def poll_tasks_loop(self):
        from src.agent.core.scanner import get_all_raw_records
        from src.agent.intelligence.inventory import find_inventory_target
        from src.agent.executor.planner import RemovalPlanner
        from src.agent.executor.runner import ActionExecutor
        from src.agent.executor.verifier import VerificationEngine
        from src.agent.intelligence.policy import SafetyPolicyEngine

        while True:
            try:
                self._poll_remote_refresh_request()
                response = self._safe_request(
                    "POST",
                    "/api/control/agent/tasks/claim",
                    json={"endpoint_id": self.machine_id, "claimed_by": self.hostname, "lease_seconds": 1800},
                )
                task_payload = response.json() if response and response.status_code == 200 else {}
                task = task_payload.get("task") if isinstance(task_payload, dict) else None
                if not task:
                    time.sleep(self.task_poll_seconds)
                    continue

                target_name = task.get("artifact_name")
                target_artifact_id = task.get("artifact_id")
                task_id = task.get("id")
                lease_token = task.get("lease_token")
                print(f"[SYNC] Claimed remote removal for: {target_name}")

                raw_all = get_all_raw_records()
                artifact = find_inventory_target(raw_all, target_name, target_artifact_id)
                if artifact is None:
                    error_message = f"Target '{target_name}' not found locally during execution sweep."
                    print(f"[SYNC] Execution Failed: {error_message}")
                    self._emit_task_event(
                        task_id,
                        lease_token,
                        "target_not_found",
                        {
                            "title": "Target Not Found",
                            "message": error_message,
                            "level": "error",
                        },
                    )
                    self._complete_task(
                        task_id,
                        lease_token,
                        "failed",
                        error_message,
                        "target_not_found",
                    )
                    # Claim the next pending task immediately instead of idling.
                    continue

                self._emit_task_event(
                    task_id,
                    lease_token,
                    "artifact_resolved",
                    {
                        "title": "Artifact Resolved",
                        "message": f"Resolved {artifact.name} ({artifact.install_type}).",
                        "artifact_id": artifact.artifact_id,
                        "install_type": artifact.install_type,
                        "level": "info",
                    },
                )
                policy = SafetyPolicyEngine()
                decision = policy.evaluate(artifact)
                self._emit_task_event(
                    task_id,
                    lease_token,
                    "policy_evaluated",
                    {
                        "title": "Policy Evaluated",
                        "message": f"Decision: {decision.get('decision', 'allow')}",
                        "decision": decision.get("decision"),
                        "risk_level": decision.get("risk_level"),
                        "level": "info",
                    },
                )
                planner = RemovalPlanner()
                plan = planner.create_plan(artifact, decision)
                self._emit_task_event(
                    task_id,
                    lease_token,
                    "plan_ready",
                    {
                        "title": "Plan Ready",
                        "message": f"Prepared {len(plan.steps)} execution step(s).",
                        "step_count": len(plan.steps),
                        "level": "info",
                    },
                )
                runner = ActionExecutor()
                execution = runner.execute(
                    plan,
                    approved=True,
                    event_callback=lambda event_type, payload: self._emit_task_event(
                        task_id,
                        lease_token,
                        event_type,
                        payload,
                    ),
                )
                verifier = VerificationEngine()
                self._emit_task_event(
                    task_id,
                    lease_token,
                    "verification_started",
                    {
                        "title": "Verification",
                        "message": "Validating that the artifact is no longer present.",
                        "level": "info",
                    },
                )
                verification = verifier.verify(artifact, execution)
                self._emit_task_event(
                    task_id,
                    lease_token,
                    "verification_completed",
                    {
                        "title": "Verification",
                        "message": verification.notes,
                        "verification_status": verification.verification_status,
                        "artifact_absent": verification.artifact_absent,
                        "residuals_found": verification.residuals_found,
                        "level": "error" if verification.verification_status == "failed" else "success",
                    },
                )

                verification_passed = verification.verification_status in {"passed", "passed_with_residuals"}
                final_status = "succeeded" if execution.status == "succeeded" and verification_passed else "failed"
                result_summary = verification.verification_status
                log_output = json.dumps(
                    {
                        "execution": execution.step_results,
                        "verification": {
                            "artifact_absent": verification.artifact_absent,
                            "verification_status": verification.verification_status,
                            "residuals_found": verification.residuals_found,
                            "notes": verification.notes,
                        },
                    }
                )
                if self._complete_task(
                    task_id,
                    lease_token,
                    final_status,
                    log_output,
                    result_summary,
                ):
                    print(f"[SYNC] Finished task {task_id}: {final_status}")
                else:
                    print(f"[SYNC] Finished task {task_id} locally, but completion was not accepted by the control plane.")

                # Publish the post-removal inventory state asynchronously so task polling is never blocked.
                self.request_inventory_sync()
                # Claim the next pending task immediately instead of waiting for the poll interval.
                continue
            except Exception as error:
                print(f"[SYNC] Polling Error: {error}")

            time.sleep(self.task_poll_seconds)


def start_workers():
    worker = ControlPlaneSyncWorker()
    with _WORKER_REGISTRY_LOCK:
        _WORKER_REGISTRY[worker.machine_id] = worker
    threading.Thread(target=worker.sync_telemetry_loop, daemon=True).start()
    threading.Thread(target=worker.poll_tasks_loop, daemon=True).start()
    print("[SYNC] Background edge telemetry daemons are active and connected to the control plane.")
    return worker


def get_registered_workers():
    with _WORKER_REGISTRY_LOCK:
        return list(_WORKER_REGISTRY.values())
