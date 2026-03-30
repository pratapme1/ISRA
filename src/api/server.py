# pyre-ignore-all-errors
# type: ignore
import json
import logging
import os
import subprocess
import sys
import uuid
import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import requests
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger("isra.server")

# Ensure dynamic pathing for modular core agent imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from src.agent.collectors.linux.binary_collector import LinuxManualBinaryCollector
from src.agent.collectors.linux.cargo_collector import LinuxCargoCollector
from src.agent.collectors.linux.cron_collector import LinuxCronCollector
from src.agent.collectors.linux.desktop_collector import LinuxDesktopCollector
from src.agent.collectors.linux.flatpak_collector import LinuxFlatpakCollector
from src.agent.collectors.linux.npm_collector import LinuxNpmCollector
from src.agent.collectors.linux.package_collector import LinuxPackageCollector
from src.agent.collectors.linux.pip_collector import LinuxPipCollector
from src.agent.collectors.linux.services_collector import LinuxServicesCollector
from src.agent.collectors.linux.snap_collector import LinuxSnapCollector
from src.agent.intelligence.inventory import build_inventory_snapshot, find_inventory_target
from src.agent.intelligence.llm_client import LLMIntrospectionClient
from src.agent.intelligence.policy import SafetyPolicyEngine
from src.agent.executor.planner import RemovalPlanner
from src.agent.executor.runner import ActionExecutor

ROLE_HIERARCHY = {
    "viewer": 0,
    "operator": 1,
    "approver": 2,
    "admin": 3,
}

CONTROL_PLANE_TOKENS = {
    os.environ.get("CONTROL_PLANE_VIEWER_TOKEN", "dev-viewer-token"): "viewer",
    os.environ.get("CONTROL_PLANE_OPERATOR_TOKEN", "dev-operator-token"): "operator",
    os.environ.get("CONTROL_PLANE_APPROVER_TOKEN", "dev-approver-token"): "approver",
    os.environ.get(
        "CONTROL_PLANE_ADMIN_TOKEN",
        os.environ.get("CONTROL_PLANE_API_TOKEN", "dev-control-plane-token"),
    ): "admin",
}
ISRA_AGENT_SHARED_KEY = os.environ.get("ISRA_AGENT_SHARED_KEY", "dev-agent-key")
CONTROL_PLANE_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("CONTROL_PLANE_ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
    if origin.strip()
]

_DEV_TOKEN_VALUES = {
    "dev-viewer-token", "dev-operator-token",
    "dev-approver-token", "dev-control-plane-token", "dev-agent-key",
}
_USING_DEV_TOKENS = bool(
    _DEV_TOKEN_VALUES.intersection(set(CONTROL_PLANE_TOKENS.keys()) | {ISRA_AGENT_SHARED_KEY})
)
_IS_PRODUCTION = bool(
    os.environ.get("ISRA_PRODUCTION") or os.environ.get("NODE_ENV") == "production"
)


def _parse_iso_timestamp(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        normalized = value.replace("Z", "+00:00")
        return datetime.fromisoformat(normalized)
    except ValueError:
        return None


def _inventory_refresh_pending(endpoint_row: Optional[Dict[str, Any]]) -> bool:
    if not endpoint_row:
        return False

    requested_at = _parse_iso_timestamp(endpoint_row.get("last_sync_requested_at"))
    if requested_at is None:
        return False

    started_at = _parse_iso_timestamp(endpoint_row.get("last_sync_started_at"))
    completed_at = _parse_iso_timestamp(endpoint_row.get("last_sync_completed_at"))
    latest_handled = max(
        [timestamp for timestamp in (started_at, completed_at) if timestamp is not None],
        default=None,
    )
    return latest_handled is None or latest_handled < requested_at


def _timestamp_value(value: Optional[str]) -> float:
    parsed = _parse_iso_timestamp(value)
    if parsed is None:
        return 0.0
    try:
        return parsed.timestamp()
    except Exception:
        return 0.0

if _USING_DEV_TOKENS:
    _level = logging.CRITICAL if _IS_PRODUCTION else logging.WARNING
    logger.log(
        _level,
        "INSECURE DEV TOKENS DETECTED. Set CONTROL_PLANE_*_TOKEN and ISRA_AGENT_SHARED_KEY "
        "environment variables before deploying to production. "
        "Set ISRA_PRODUCTION=1 to block all requests when dev tokens are in use.",
    )


class ControlPlaneStore:
    def __init__(self):
        self.supabase_url = os.environ.get("SUPABASE_URL", "").rstrip("/")
        self.supabase_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
        self.request_timeout = int(os.environ.get("ISRA_SUPABASE_TIMEOUT_SECONDS", "60"))
        self.inventory_batch_size = max(25, int(os.environ.get("ISRA_SUPABASE_INVENTORY_BATCH_SIZE", "100")))
        self._task_events: Dict[str, List[Dict[str, Any]]] = {}
        self._task_event_lock = threading.Lock()
        self._cache_lock = threading.Lock()
        self._cache: Dict[str, Dict[str, Any]] = {}
        self.inventory_cache_ttl = max(2, int(os.environ.get("ISRA_CONTROL_PLANE_INVENTORY_CACHE_SECONDS", "120")))
        self.jobs_cache_ttl = max(1, int(os.environ.get("ISRA_CONTROL_PLANE_JOBS_CACHE_SECONDS", "5")))
        self.endpoints_cache_ttl = max(2, int(os.environ.get("ISRA_CONTROL_PLANE_ENDPOINTS_CACHE_SECONDS", "60")))

    def is_configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_key)

    def _headers(self) -> Dict[str, str]:
        return {
            "apikey": self.supabase_key,
            "Authorization": f"Bearer {self.supabase_key}",
            "Content-Type": "application/json",
            "Accept-Profile": "isra",
            "Content-Profile": "isra",
        }

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Optional[Any] = None,
        prefer: Optional[str] = None,
    ) -> requests.Response:
        if not self.is_configured():
            raise HTTPException(status_code=503, detail="Supabase control plane is not configured.")

        headers = self._headers()
        if prefer:
            headers["Prefer"] = prefer

        response = requests.request(
            method=method,
            url=f"{self.supabase_url}{path}",
            headers=headers,
            json=json_body,
            timeout=self.request_timeout,
        )
        if response.status_code >= 400:
            raise HTTPException(
                status_code=502,
                detail={
                    "message": "Supabase request failed.",
                    "status_code": response.status_code,
                    "body": response.text,
                },
        )
        return response

    def _quoted(self, value: Any) -> str:
        return quote(str(value), safe="")

    def _fetch_all(self, path: str, page_size: int = 1000) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        offset = 0

        while True:
            separator = "&" if "?" in path else "?"
            response = self._request(
                "GET",
                f"{path}{separator}limit={page_size}&offset={offset}",
            )
            page = response.json()
            if not page:
                break
            rows.extend(page)
            if len(page) < page_size:
                break
            offset += page_size

        return rows

    def _cache_get(self, key: str, ttl_seconds: int) -> Optional[List[Dict[str, Any]]]:
        now = time.monotonic()
        with self._cache_lock:
            cached = self._cache.get(key)
            if not cached:
                return None
            if now - float(cached.get("stored_at", 0.0)) > ttl_seconds:
                self._cache.pop(key, None)
                return None
            return list(cached.get("rows", []))

    def _cache_set(self, key: str, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        with self._cache_lock:
            self._cache[key] = {
                "stored_at": time.monotonic(),
                "rows": list(rows),
            }
        return rows

    def _cache_invalidate(self, *keys: str) -> None:
        with self._cache_lock:
            for key in keys:
                self._cache.pop(key, None)

    def _effective_endpoint_rows(self, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        newest_by_host: Dict[str, Dict[str, Any]] = {}
        for row in rows:
            endpoint_id = row.get("id")
            hostname = str(row.get("hostname") or "").strip().lower()
            group_key = hostname or f"id:{endpoint_id}"
            current = newest_by_host.get(group_key)
            row_rank = (
                _timestamp_value(row.get("last_seen")),
                _timestamp_value(row.get("last_sync_completed_at")),
                _timestamp_value(row.get("created_at")),
            )
            current_rank = (
                _timestamp_value(current.get("last_seen")) if current else 0.0,
                _timestamp_value(current.get("last_sync_completed_at")) if current else 0.0,
                _timestamp_value(current.get("created_at")) if current else 0.0,
            )
            if current is None or row_rank > current_rank:
                newest_by_host[group_key] = row

        return sorted(
            newest_by_host.values(),
            key=lambda row: (
                _timestamp_value(row.get("last_seen")),
                _timestamp_value(row.get("created_at")),
            ),
            reverse=True,
        )

    def list_inventory(self) -> List[Dict[str, Any]]:
        cached = self._cache_get("inventory", self.inventory_cache_ttl)
        if cached is not None:
            return cached

        effective_endpoint_ids = {row.get("id") for row in self.list_endpoints() if row.get("id")}
        rows = self._fetch_all(
            "/rest/v1/inventory"
            "?select=artifact_id,owner_artifact_id,endpoint_id,name,normalized_name,version,publisher,install_type,artifact_role,install_scope,owner_user,risk_level,size_bytes,install_date,last_seen_at"
            "&order=risk_level.asc,name.asc"
            "&status=eq.present&artifact_id=not.is.null",
        )
        if effective_endpoint_ids:
            rows = [row for row in rows if row.get("endpoint_id") in effective_endpoint_ids]
        return self._cache_set("inventory", rows)

    def list_endpoints(self) -> List[Dict[str, Any]]:
        cached = self._cache_get("endpoints", self.endpoints_cache_ttl)
        if cached is not None:
            return cached

        rows = self._fetch_all(
            "/rest/v1/endpoints"
            "?select=id,hostname,os_info,status,artifact_count,created_at,last_seen,"
            "last_sync_requested_at,last_sync_started_at,last_sync_completed_at,last_sync_status,"
            "last_sync_artifact_count,last_sync_error,sync_interval_seconds"
            "&order=last_seen.desc",
        )
        return self._cache_set("endpoints", self._effective_endpoint_rows(rows))

    def get_endpoint(self, endpoint_id: str) -> Optional[Dict[str, Any]]:
        rows = self._request(
            "GET",
            "/rest/v1/endpoints"
            "?select=id,hostname,os_info,status,artifact_count,created_at,last_seen,"
            "last_sync_requested_at,last_sync_started_at,last_sync_completed_at,last_sync_status,"
            "last_sync_artifact_count,last_sync_error,sync_interval_seconds"
            f"&id=eq.{self._quoted(endpoint_id)}&limit=1",
        ).json()
        return rows[0] if rows else None

    def request_inventory_refresh(self, endpoint_id: Optional[str] = None) -> int:
        now = datetime.utcnow().isoformat()

        if endpoint_id:
            endpoint_row = self.get_endpoint(endpoint_id)
            target_ids = [endpoint_id] if endpoint_row else []
        else:
            target_ids = [
                row["id"]
                for row in self.list_endpoints()
                if row.get("id")
            ]

        if not target_ids:
            return 0

        chunk_size = 100
        for start in range(0, len(target_ids), chunk_size):
            chunk = target_ids[start : start + chunk_size]
            joined_ids = ",".join(self._quoted(row_id) for row_id in chunk)
            self._request(
                "PATCH",
                f"/rest/v1/endpoints?id=in.({joined_ids})",
                json_body={
                    "last_sync_requested_at": now,
                    "last_sync_error": None,
                },
                prefer="return=minimal",
            )

        self._cache_invalidate("endpoints")
        return len(target_ids)

    def worker_snapshots_from_endpoints(self, endpoints: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        snapshots: List[Dict[str, Any]] = []
        for endpoint in endpoints:
            endpoint_id = endpoint.get("id")
            hostname = endpoint.get("hostname")
            if not endpoint_id or not hostname:
                continue
            snapshots.append(
                {
                    "endpoint_id": endpoint_id,
                    "hostname": hostname,
                    "in_progress": endpoint.get("last_sync_status") == "running",
                    "last_sync_started_at": endpoint.get("last_sync_started_at"),
                    "last_sync_completed_at": endpoint.get("last_sync_completed_at"),
                    "last_sync_status": endpoint.get("last_sync_status") or "idle",
                    "last_sync_artifact_count": endpoint.get("last_sync_artifact_count"),
                    "last_sync_error": endpoint.get("last_sync_error"),
                    "last_sync_requested_at": endpoint.get("last_sync_requested_at"),
                    "sync_interval_seconds": endpoint.get("sync_interval_seconds"),
                }
            )
        return snapshots

    def list_jobs(self) -> List[Dict[str, Any]]:
        cached = self._cache_get("jobs", self.jobs_cache_ttl)
        if cached is not None:
            return cached

        rows = self._fetch_all(
            "/rest/v1/removal_tasks"
            "?select=id,endpoint_id,artifact_id,artifact_name,status,issuer,created_at,started_at,completed_at,updated_at,result_summary"
            "&order=updated_at.desc&order=created_at.desc"
        )
        return self._cache_set("jobs", rows)

    def get_job(self, task_id: str) -> Optional[Dict[str, Any]]:
        rows = self._request(
            "GET",
            f"/rest/v1/removal_tasks?select=*&id=eq.{self._quoted(task_id)}&limit=1",
        ).json()
        return rows[0] if rows else None

    def _normalize_event(self, task_id: str, seq: int, event: Dict[str, Any]) -> Dict[str, Any]:
        normalized = dict(event)
        normalized["task_id"] = task_id
        normalized["seq"] = normalized.get("seq") or seq
        normalized["timestamp"] = normalized.get("timestamp") or datetime.utcnow().isoformat()
        normalized["event_type"] = normalized.get("event_type") or "info"
        return normalized

    def record_task_event(self, task_id: str, event_type: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = payload or {}
        with self._task_event_lock:
            events = self._task_events.setdefault(task_id, [])
            event = self._normalize_event(
                task_id,
                len(events) + 1,
                {
                    "event_type": event_type,
                    **payload,
                },
            )
            events.append(event)
            return event

    def _synthesize_events_from_job(self, task_row: Dict[str, Any]) -> List[Dict[str, Any]]:
        raw_output = task_row.get("log_output")
        if not raw_output:
            return []

        try:
            parsed = json.loads(raw_output)
        except json.JSONDecodeError:
            return [
                self._normalize_event(
                    str(task_row["id"]),
                    1,
                    {
                        "event_type": "job_output",
                        "title": "Execution Output",
                        "message": str(raw_output),
                        "level": "info",
                        "timestamp": task_row.get("updated_at") or task_row.get("completed_at") or task_row.get("created_at"),
                    },
                )
            ]

        if isinstance(parsed, dict) and isinstance(parsed.get("events"), list):
            return [
                self._normalize_event(str(task_row["id"]), index, dict(event))
                for index, event in enumerate(parsed["events"], start=1)
            ]

        events: List[Dict[str, Any]] = []
        if isinstance(parsed, dict):
            execution = parsed.get("execution") or []
            for step_index, step in enumerate(execution, start=1):
                command = str(step.get("command") or "").strip()
                step_status = step.get("status") or "unknown"
                events.append(
                    self._normalize_event(
                        str(task_row["id"]),
                        len(events) + 1,
                        {
                            "event_type": "step_completed",
                            "title": step.get("step_id") or f"Step {step_index}",
                            "message": command or "Removal step finished.",
                            "step_status": step_status,
                            "command": command,
                            "stdout": step.get("stdout"),
                            "stderr": step.get("stderr"),
                            "level": "error" if step_status in {"failed", "error"} else "info",
                            "timestamp": task_row.get("updated_at") or task_row.get("completed_at") or task_row.get("created_at"),
                        },
                    )
                )

            verification = parsed.get("verification")
            if isinstance(verification, dict):
                events.append(
                    self._normalize_event(
                        str(task_row["id"]),
                        len(events) + 1,
                        {
                            "event_type": "verification_completed",
                            "title": "Verification",
                            "message": verification.get("notes") or "Verification finished.",
                            "verification_status": verification.get("verification_status"),
                            "residuals_found": verification.get("residuals_found") or [],
                            "level": "error" if verification.get("verification_status") == "failed" else "info",
                            "timestamp": task_row.get("completed_at") or task_row.get("updated_at") or task_row.get("created_at"),
                        },
                    )
                )

        return events

    def list_job_events(self, task_id: str, since: int = 0) -> List[Dict[str, Any]]:
        with self._task_event_lock:
            live_events = [dict(event) for event in self._task_events.get(task_id, []) if int(event.get("seq", 0)) > since]
        if live_events:
            return live_events

        task_row = self.get_job(task_id)
        if task_row is None:
            return []

        persisted = self._synthesize_events_from_job(task_row)
        return [event for event in persisted if int(event.get("seq", 0)) > since]

    def _serialize_log_output(self, task_id: str, log_output: str) -> str:
        if log_output:
            try:
                payload = json.loads(log_output)
                if not isinstance(payload, dict):
                    payload = {"raw_output": payload}
            except json.JSONDecodeError:
                payload = {"raw_output": log_output}
        else:
            payload = {}

        payload["events"] = self.list_job_events(task_id, since=0)
        return json.dumps(payload)

    def _present_inventory_row(self, endpoint_id: str, artifact_id: Optional[str], artifact_name: str) -> Optional[Dict[str, Any]]:
        queries = []
        if artifact_id:
            queries.append(
                (
                    "/rest/v1/inventory?select=id,endpoint_id,artifact_id,name,normalized_name,status"
                    f"&endpoint_id=eq.{self._quoted(endpoint_id)}"
                    f"&artifact_id=eq.{self._quoted(artifact_id)}"
                    "&status=eq.present&limit=1"
                )
            )

        queries.append(
            (
                "/rest/v1/inventory?select=id,endpoint_id,artifact_id,name,normalized_name,status"
                f"&endpoint_id=eq.{self._quoted(endpoint_id)}"
                f"&name=eq.{self._quoted(artifact_name)}"
                "&status=eq.present&limit=1"
            )
        )

        normalized_name = artifact_name.lower().replace(" ", "-")
        if normalized_name != artifact_name:
            queries.append(
                (
                    "/rest/v1/inventory?select=id,endpoint_id,artifact_id,name,normalized_name,status"
                    f"&endpoint_id=eq.{self._quoted(endpoint_id)}"
                    f"&normalized_name=eq.{self._quoted(normalized_name)}"
                    "&status=eq.present&limit=1"
                )
            )

        for query in queries:
            rows = self._request("GET", query).json()
            if rows:
                return rows[0]
        return None

    def _existing_removal_task(
        self,
        endpoint_id: str,
        artifact_name: str,
        artifact_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        queries = []
        if artifact_id:
            queries.append(
                (
                    "/rest/v1/removal_tasks?select=*"
                    f"&endpoint_id=eq.{self._quoted(endpoint_id)}"
                    f"&artifact_id=eq.{self._quoted(artifact_id)}"
                    "&status=in.(pending,executing)"
                    "&order=created_at.desc&limit=1"
                )
            )

        queries.append(
            (
                "/rest/v1/removal_tasks?select=*"
                f"&endpoint_id=eq.{self._quoted(endpoint_id)}"
                f"&artifact_name=eq.{self._quoted(artifact_name)}"
                "&status=in.(pending,executing)"
                "&order=created_at.desc&limit=1"
            )
        )

        for query in queries:
            rows = self._request("GET", query).json()
            if rows:
                return rows[0]
        return None

    def _patch_removed_inventory_rows(self, row_ids: List[str], now_iso: str) -> None:
        if not row_ids:
            return

        chunk_size = self.inventory_batch_size
        for start in range(0, len(row_ids), chunk_size):
            chunk = row_ids[start : start + chunk_size]
            joined_ids = ",".join(self._quoted(row_id) for row_id in chunk)
            self._request(
                "PATCH",
                f"/rest/v1/inventory?id=in.({joined_ids})",
                json_body={"status": "removed", "last_seen_at": now_iso},
                prefer="return=minimal",
            )

    def _refresh_endpoint_artifact_count(self, endpoint_id: str, last_seen: Optional[str] = None) -> None:
        present_count = len(
            self._fetch_all(
                f"/rest/v1/inventory?select=id&endpoint_id=eq.{self._quoted(endpoint_id)}&status=eq.present&artifact_id=not.is.null",
            )
        )
        patch_body: Dict[str, Any] = {
            "artifact_count": present_count,
            "status": "online",
        }
        if last_seen:
            patch_body["last_seen"] = last_seen
        self._request(
            "PATCH",
            f"/rest/v1/endpoints?id=eq.{self._quoted(endpoint_id)}",
            json_body=patch_body,
            prefer="return=minimal",
        )

    def enqueue_removal(self, endpoint_id: str, artifact_name: str, issuer: str, artifact_id: Optional[str] = None) -> Dict[str, Any]:
        existing_task = self._existing_removal_task(endpoint_id, artifact_name, artifact_id)
        if existing_task:
            return existing_task

        inventory_row = self._present_inventory_row(endpoint_id, artifact_id, artifact_name)
        if inventory_row is None:
            raise HTTPException(status_code=404, detail="The selected artifact is no longer present in inventory.")

        resolved_artifact_id = inventory_row.get("artifact_id")
        resolved_name = inventory_row.get("name") or artifact_name

        existing_task = self._existing_removal_task(endpoint_id, resolved_name, resolved_artifact_id)
        if existing_task:
            return existing_task

        payload = [
            {
                "endpoint_id": endpoint_id,
                "artifact_id": resolved_artifact_id,
                "artifact_name": resolved_name,
                "status": "pending",
                "issuer": issuer,
                "updated_at": datetime.utcnow().isoformat(),
            }
        ]
        response = self._request(
            "POST",
            "/rest/v1/removal_tasks",
            json_body=payload,
            prefer="return=representation",
        )
        rows = response.json()
        task = rows[0] if rows else {}
        if task:
            self._cache_invalidate("jobs")
            self.record_task_event(
                str(task["id"]),
                "job_queued",
                {
                    "title": "Queuing",
                    "message": f"{resolved_name} is queued for removal.",
                    "artifact_name": resolved_name,
                    "artifact_id": resolved_artifact_id,
                    "level": "info",
                    "timestamp": task.get("created_at") or datetime.utcnow().isoformat(),
                },
            )
        return task

    def upsert_endpoint(self, endpoint: Dict[str, Any]) -> None:
        self._request(
            "POST",
            "/rest/v1/endpoints",
            json_body=endpoint,
            prefer="resolution=merge-duplicates,return=minimal",
        )
        self._cache_invalidate("endpoints")

    def sync_inventory(self, endpoint_id: str, artifacts: List[Dict[str, Any]]) -> Dict[str, int]:
        now = datetime.utcnow().isoformat()
        self._request(
            "PATCH",
            f"/rest/v1/inventory?endpoint_id=eq.{self._quoted(endpoint_id)}&status=eq.present&artifact_id=is.null",
            json_body={"status": "removed", "last_seen_at": now},
            prefer="return=minimal",
        )

        existing_rows = self._fetch_all(
            f"/rest/v1/inventory?select=id,artifact_id&endpoint_id=eq.{self._quoted(endpoint_id)}&status=eq.present&artifact_id=not.is.null",
        )

        existing_by_artifact_id = {row["artifact_id"]: row for row in existing_rows if row.get("artifact_id")}
        seen_artifact_ids = set()
        payload: List[Dict[str, Any]] = []

        for artifact in artifacts:
            artifact_id = str(artifact["artifact_id"])
            seen_artifact_ids.add(artifact_id)
            payload.append(
                {
                    "endpoint_id": endpoint_id,
                    "artifact_id": artifact_id,
                    "normalized_name": artifact.get("normalized_name"),
                    "artifact_role": artifact.get("artifact_role", "application"),
                    "install_scope": artifact.get("install_scope"),
                    "owner_user": artifact.get("owner_user"),
                    "name": artifact["name"],
                    "version": artifact.get("version"),
                    "publisher": artifact.get("publisher"),
                    "install_type": artifact.get("install_type"),
                    "owner_artifact_id": artifact.get("owner_artifact_id"),
                    "install_date": artifact.get("install_date"),
                    "size_bytes": artifact.get("size_bytes"),
                    "risk_level": artifact.get("risk_level", "low"),
                    "status": "present",
                    "last_seen_at": now,
                }
            )

        if payload:
            chunk_size = self.inventory_batch_size
            for start in range(0, len(payload), chunk_size):
                chunk = payload[start : start + chunk_size]
                self._request(
                    "POST",
                    "/rest/v1/inventory?on_conflict=endpoint_id,artifact_id",
                    json_body=chunk,
                    prefer="resolution=merge-duplicates,return=minimal",
                )

        removed_ids = [
            row["id"]
            for artifact_id, row in existing_by_artifact_id.items()
            if artifact_id not in seen_artifact_ids
        ]
        self._patch_removed_inventory_rows(removed_ids, now)
        removed_count = len(removed_ids)
        self._refresh_endpoint_artifact_count(endpoint_id, now)
        self._cache_invalidate("inventory", "endpoints")
        return {"present": len(payload), "removed": removed_count}

    def claim_removal_task(self, endpoint_id: str, claimed_by: str, lease_seconds: int) -> Optional[Dict[str, Any]]:
        now = datetime.utcnow()
        lease_expires_at = datetime.utcfromtimestamp(now.timestamp() + lease_seconds).isoformat()
        released_at = now.isoformat()

        self._request(
            "PATCH",
            f"/rest/v1/removal_tasks?endpoint_id=eq.{self._quoted(endpoint_id)}&status=eq.executing&lease_expires_at=lt.{self._quoted(released_at)}",
            json_body={
                "status": "pending",
                "claimed_at": None,
                "claimed_by": None,
                "lease_token": None,
                "lease_expires_at": None,
                "updated_at": released_at,
            },
            prefer="return=minimal",
        )

        rows = self._request(
            "GET",
            f"/rest/v1/removal_tasks?select=*&endpoint_id=eq.{self._quoted(endpoint_id)}&status=eq.pending&order=created_at.asc&limit=5",
        ).json()
        for task in rows:
            claimed_at = datetime.utcnow().isoformat()
            lease_token = uuid.uuid4().hex
            response = self._request(
                "PATCH",
                f"/rest/v1/removal_tasks?id=eq.{self._quoted(task['id'])}&status=eq.pending",
                json_body={
                    "status": "executing",
                    "claimed_at": claimed_at,
                    "claimed_by": claimed_by,
                    "lease_token": lease_token,
                    "lease_expires_at": lease_expires_at,
                    "started_at": claimed_at,
                    "updated_at": claimed_at,
                },
                prefer="return=representation",
            )
            claimed_rows = response.json()
            if not claimed_rows:
                continue
            task_row = claimed_rows[0]
            task_row["lease_token"] = lease_token
            self.record_task_event(
                str(task_row["id"]),
                "job_claimed",
                {
                    "title": "Initiated",
                    "message": f"{claimed_by} started processing this removal.",
                    "claimed_by": claimed_by,
                    "status": "executing",
                    "level": "info",
                    "timestamp": claimed_at,
                },
            )
            self._cache_invalidate("jobs")
            return task_row
        return None

    def complete_task(self, task_id: str, lease_token: str, status: str, log_output: str, result_summary: str) -> None:
        completed_at = datetime.utcnow().isoformat()
        self.record_task_event(
            str(task_id),
            "job_completed",
            {
                "title": "Succeeded" if status == "succeeded" else "Failed",
                "message": result_summary or status,
                "status": status,
                "result_summary": result_summary,
                "level": "error" if status == "failed" else "success",
                "timestamp": completed_at,
            },
        )
        stored_log_output = self._serialize_log_output(task_id, log_output)
        response = self._request(
            "PATCH",
            f"/rest/v1/removal_tasks?id=eq.{self._quoted(task_id)}&status=eq.executing&lease_token=eq.{self._quoted(lease_token)}",
            json_body={
                "status": status,
                "log_output": stored_log_output,
                "result_summary": result_summary,
                "completed_at": completed_at,
                "lease_token": None,
                "lease_expires_at": None,
                "updated_at": completed_at,
            },
            prefer="return=representation",
        )
        rows = response.json()
        if not rows:
            raise HTTPException(status_code=409, detail="Task completion rejected because the lease is no longer valid.")
        task_row = rows[0]
        self._cache_invalidate("jobs")

        if status != "succeeded":
            return

        endpoint_id = task_row.get("endpoint_id")
        artifact_id = task_row.get("artifact_id")
        artifact_name = task_row.get("artifact_name")
        if not endpoint_id:
            return

        if artifact_id:
            self._request(
                "PATCH",
                f"/rest/v1/inventory?endpoint_id=eq.{self._quoted(endpoint_id)}&artifact_id=eq.{self._quoted(artifact_id)}&status=eq.present",
                json_body={"status": "removed", "last_seen_at": completed_at},
                prefer="return=minimal",
            )
            self._request(
                "PATCH",
                f"/rest/v1/inventory?endpoint_id=eq.{self._quoted(endpoint_id)}&owner_artifact_id=eq.{self._quoted(artifact_id)}&status=eq.present",
                json_body={"status": "removed", "last_seen_at": completed_at},
                prefer="return=minimal",
            )
            self._refresh_endpoint_artifact_count(endpoint_id, completed_at)
            self._cache_invalidate("inventory", "endpoints")
            return

        self._request(
            "PATCH",
            f"/rest/v1/inventory?endpoint_id=eq.{self._quoted(endpoint_id)}&name=eq.{self._quoted(artifact_name)}&status=eq.present",
            json_body={"status": "removed", "last_seen_at": completed_at},
            prefer="return=minimal",
        )
        self._refresh_endpoint_artifact_count(endpoint_id, completed_at)
        self._cache_invalidate("inventory", "endpoints")


control_plane_store = ControlPlaneStore()
app = FastAPI(title="ISRA Target API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=CONTROL_PLANE_ALLOWED_ORIGINS or ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def production_token_guard(request: Request, call_next):
    """Block all requests when production mode is active but dev tokens are still in use."""
    if _IS_PRODUCTION and _USING_DEV_TOKENS and request.url.path != "/health":
        return JSONResponse(
            status_code=503,
            content={
                "detail": (
                    "Server started with insecure dev tokens. "
                    "Set CONTROL_PLANE_VIEWER_TOKEN, CONTROL_PLANE_OPERATOR_TOKEN, "
                    "CONTROL_PLANE_ADMIN_TOKEN, and ISRA_AGENT_SHARED_KEY environment variables."
                )
            },
        )
    return await call_next(request)


@app.get("/health")
def health_check():
    """Liveness probe — returns store configuration status and token security posture."""
    return {
        "status": "ok",
        "store": "configured" if control_plane_store.is_configured() else "unconfigured",
        "dev_tokens": _USING_DEV_TOKENS,
        "production_mode": _IS_PRODUCTION,
    }


static_dir = os.path.join(os.path.dirname(__file__), "static")
app.mount("/static", StaticFiles(directory=static_dir), name="static")


def _authenticate_control_plane(request: Request) -> str:
    auth_header = request.headers.get("authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid control-plane token.")
    token = auth_header.split(" ", 1)[1]
    role = CONTROL_PLANE_TOKENS.get(token)
    if role is None:
        raise HTTPException(status_code=401, detail="Invalid control-plane token.")
    return role


def _require_control_plane_role(request: Request, minimum_role: str) -> str:
    role = _authenticate_control_plane(request)
    if ROLE_HIERARCHY[role] < ROLE_HIERARCHY[minimum_role]:
        raise HTTPException(status_code=403, detail=f"{minimum_role} role required.")
    return role


def _require_agent_key(request: Request) -> None:
    if request.headers.get("x-isra-agent-key") != ISRA_AGENT_SHARED_KEY:
        raise HTTPException(status_code=401, detail="Invalid agent key.")


def serve_json_file(path: str) -> str:
    with open(path, "r", encoding="utf-8") as file_handle:
        return file_handle.read()


@app.get("/", response_class=HTMLResponse)
def serve_dashboard():
    return serve_json_file(os.path.join(static_dir, "index.html"))


def get_all_raw_records():
    """Pools telemetry across all active system sensors."""
    _scan_logger = logging.getLogger("isra.scan")
    _scan_logger.info("Starting OS-wide software artifact scan...")
    collectors = [
        LinuxPackageCollector(),
        LinuxSnapCollector(),
        LinuxFlatpakCollector(),
        LinuxManualBinaryCollector(),
        LinuxDesktopCollector(),
        LinuxServicesCollector(),
        LinuxCronCollector(),
        LinuxPipCollector(),
        LinuxNpmCollector(),
        LinuxCargoCollector(),
    ]
    raw = []
    for collector in collectors:
        try:
            name = collector.__class__.__name__
            if collector.is_available():
                _scan_logger.info("Running %s...", name)
                items = collector.collect()
                _scan_logger.info("%s found %d items.", name, len(items))
                raw.extend(items)
            else:
                _scan_logger.debug("%s skipped (not available).", name)
        except Exception as error:
            _scan_logger.error("Critical failure in %s: %s", collector.__class__.__name__, error)

    _scan_logger.info("Completed scan. Total artifacts found: %d", len(raw))
    return raw


@app.get("/api/discover/{target}")
def api_discover_target(target: str):
    raw_all = get_all_raw_records()
    snapshot = build_inventory_snapshot(raw_all)
    target_lower = target.lower()
    matches = [
        item
        for item in snapshot
        if target_lower in str(item["name"]).lower()
        or target_lower in str(item.get("normalized_name") or "").lower()
    ]
    if not matches:
        return {"status": "error", "message": f"Target '{target}' not found using global fuzzy search."}
    return {"status": "success", "artifacts": matches}


@app.get("/api/inventory")
def api_get_inventory():
    raw_all = get_all_raw_records()
    results = build_inventory_snapshot(raw_all)
    return {"status": "success", "total_records": len(results), "artifacts": results}


class AIInsightRequest(BaseModel):
    name: str
    install_type: str
    risk_level: str
    decision: str


@app.post("/api/ai-insight")
def api_ai_insight(req: AIInsightRequest):
    client = LLMIntrospectionClient()
    try:
        report = client.generate_reasoning(req.name, req.install_type, req.risk_level, req.decision)
        return {"status": "success", "ai_summary": report}
    except Exception as error:
        return {"status": "error", "message": str(error)}


@app.post("/api/system/autoremove")
def api_system_autoremove():
    try:
        import shutil

        commands = []
        if shutil.which("apt-get"):
            commands.extend(
                [
                    ["sudo", "apt-get", "autoremove", "--purge", "-y"],
                    ["sudo", "apt-get", "clean", "-y"],
                ]
            )
        elif shutil.which("dnf"):
            commands.extend(
                [
                    ["sudo", "dnf", "autoremove", "-y"],
                    ["sudo", "dnf", "clean", "all"],
                ]
            )
        elif shutil.which("pacman"):
            commands.extend(
                [
                    ["sudo", "pacman", "-Sc", "--noconfirm"],
                    ["sudo", "sh", "-c", "pacman -Qtdq | pacman -Rns - --noconfirm || true"],
                ]
            )

        commands.extend(
            [
                ["pip", "cache", "purge"],
                ["npm", "cache", "clean", "--force"],
                ["sudo", "journalctl", "--vacuum-time=3d"],
            ]
        )

        log = []
        for cmd in commands:
            result = subprocess.run(cmd, capture_output=True, text=True, check=False)
            log.append(
                {
                    "command": " ".join(cmd),
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "status": "SUCCESS" if result.returncode == 0 else "FAIL",
                }
            )

        return {"status": "success", "message": "OS-wide systemic purge completed.", "log": log}
    except Exception as error:
        return {"status": "error", "message": str(error)}


@app.post("/api/remove/{target}")
def api_remove_target(target: str):
    raw_all = get_all_raw_records()
    artifact = find_inventory_target(raw_all, target)
    if artifact is None:
        return {"status": "error", "message": f"Target '{target}' not found. It may have already been removed."}

    policy = SafetyPolicyEngine()
    decision = policy.evaluate(artifact)
    if decision["decision"] == "block_action":
        return {"status": "error", "message": "Target is protected by the safety policy.", "decision": decision}

    planner = RemovalPlanner()
    plan = planner.create_plan(artifact, decision)
    runner = ActionExecutor()
    execution = runner.execute(plan, approved=True)
    return {"status": "success", "final_outcome": execution.final_outcome, "log": execution.step_results}


@app.post("/api/clean/{target}")
def api_clean_target(target: str):
    import shutil

    user_home = Path.home()
    clean_paths = [
        user_home / ".config" / target,
        user_home / ".cache" / target,
        user_home / ".local" / "share" / target,
        Path("/etc") / target,
        Path("/var/log") / target,
    ]

    cleaned = []
    failed = []
    for path in clean_paths:
        if not path.exists():
            continue
        try:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
            cleaned.append(str(path))
        except Exception:
            failed.append(f"{path}: permission denied")

    message = f"Cleaned {len(cleaned)} residual contexts."
    if failed:
        message += f" ({len(failed)} paths require elevated follow-up.)"
    return {"status": "success", "message": message, "cleaned": cleaned, "failed": failed}


class ControlPlaneRemovalRequest(BaseModel):
    endpoint_id: str
    artifact_name: str
    artifact_id: Optional[str] = None
    issuer: str = "Admin Dashboard"


class AgentHeartbeatRequest(BaseModel):
    endpoint_id: str = Field(..., alias="id")
    hostname: str
    os_info: str
    status: str = "online"
    last_sync_started_at: Optional[str] = None
    last_sync_completed_at: Optional[str] = None
    last_sync_status: Optional[str] = None
    last_sync_artifact_count: Optional[int] = None
    last_sync_error: Optional[str] = None
    sync_interval_seconds: Optional[int] = None


class ArtifactRecord(BaseModel):
    artifact_id: str
    name: str
    install_type: Optional[str] = None
    normalized_name: Optional[str] = None
    artifact_role: Optional[str] = "application"
    install_scope: Optional[str] = None
    owner_user: Optional[str] = None
    version: Optional[str] = None
    publisher: Optional[str] = None
    owner_artifact_id: Optional[str] = None
    install_date: Optional[str] = None
    size_bytes: Optional[int] = None
    risk_level: str = "low"
    primary_path: Optional[str] = None


class AgentInventorySyncRequest(BaseModel):
    endpoint_id: str
    artifacts: List[ArtifactRecord]


class AgentTaskClaimRequest(BaseModel):
    endpoint_id: str
    claimed_by: Optional[str] = None
    lease_seconds: int = 900


class AgentTaskCompleteRequest(BaseModel):
    lease_token: str
    status: str
    log_output: str
    result_summary: str


class AgentTaskEventRequest(BaseModel):
    lease_token: Optional[str] = None
    event_type: str
    payload: Dict[str, Any] = Field(default_factory=dict)


class ControlPlaneInventoryRefreshRequest(BaseModel):
    endpoint_id: Optional[str] = None


@app.get("/api/control/inventory")
def control_inventory(request: Request):
    _require_control_plane_role(request, "viewer")
    return {"artifacts": control_plane_store.list_inventory()}


@app.get("/api/control/snapshot")
def control_snapshot(request: Request):
    _require_control_plane_role(request, "viewer")
    # Fetch all four data sources in parallel to reduce wall-clock latency
    with ThreadPoolExecutor(max_workers=4) as pool:
        f_inventory = pool.submit(control_plane_store.list_inventory)
        f_endpoints = pool.submit(control_plane_store.list_endpoints)
        f_jobs = pool.submit(control_plane_store.list_jobs)
        f_workers = pool.submit(_get_sync_workers)
        inventory = f_inventory.result()
        endpoints = f_endpoints.result()
        jobs = f_jobs.result()
        workers = _merge_worker_snapshots(
            endpoints,
            [w.snapshot_status() for w in f_workers.result()],
        )
    return {
        "artifacts": inventory,
        "endpoints": endpoints,
        "jobs": jobs,
        "workers": workers,
    }


def _get_sync_workers():
    try:
        from src.agent.core.sync_worker import get_registered_workers

        return get_registered_workers()
    except Exception:
        return []


def _merge_worker_snapshots(endpoints: List[Dict[str, Any]], live_workers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    merged = {
        worker["endpoint_id"]: worker
        for worker in control_plane_store.worker_snapshots_from_endpoints(endpoints)
        if worker.get("endpoint_id")
    }
    for worker in live_workers:
        endpoint_id = worker.get("endpoint_id")
        if endpoint_id:
            merged[endpoint_id] = worker
    return list(merged.values())


@app.get("/api/control/inventory/status")
def control_inventory_status(request: Request):
    _require_control_plane_role(request, "viewer")
    endpoints = control_plane_store.list_endpoints()
    workers = _merge_worker_snapshots(
        endpoints,
        [worker.snapshot_status() for worker in _get_sync_workers()],
    )
    return {"workers": workers}


@app.post("/api/control/inventory/refresh")
def control_inventory_refresh(payload: ControlPlaneInventoryRefreshRequest, request: Request):
    _require_control_plane_role(request, "operator")
    requested = control_plane_store.request_inventory_refresh(payload.endpoint_id)
    workers = _get_sync_workers()
    if payload.endpoint_id:
        workers = [worker for worker in workers if worker.machine_id == payload.endpoint_id]

    for worker in workers:
        worker.request_inventory_sync()

    return {
        "status": "accepted",
        "requested": max(requested, len(workers)),
        "endpoint_id": payload.endpoint_id,
    }


@app.get("/api/control/endpoints")
def control_endpoints(request: Request):
    _require_control_plane_role(request, "viewer")
    return {"endpoints": control_plane_store.list_endpoints()}


@app.get("/api/control/jobs")
def control_jobs(request: Request):
    _require_control_plane_role(request, "viewer")
    return {"jobs": control_plane_store.list_jobs()}


@app.get("/api/control/jobs/{task_id}/events")
async def control_job_events(task_id: str, request: Request, since: int = 0, stream: bool = False):
    _require_control_plane_role(request, "viewer")

    if not stream:
        return {"events": control_plane_store.list_job_events(task_id, since=since)}

    async def event_stream():
        cursor = since
        while True:
            if await request.is_disconnected():
                break

            events = control_plane_store.list_job_events(task_id, since=cursor)
            for event in events:
                cursor = max(cursor, int(event.get("seq", cursor)))
                yield f"data: {json.dumps(event)}\n\n"

            task_row = control_plane_store.get_job(task_id)
            if task_row and task_row.get("status") in {"succeeded", "failed"}:
                trailing = control_plane_store.list_job_events(task_id, since=cursor)
                if trailing:
                    for event in trailing:
                        cursor = max(cursor, int(event.get("seq", cursor)))
                        yield f"data: {json.dumps(event)}\n\n"
                break

            yield ": keep-alive\n\n"
            await asyncio.sleep(0.75)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/control/removals")
def control_enqueue_removal(payload: ControlPlaneRemovalRequest, request: Request):
    _require_control_plane_role(request, "operator")
    task = control_plane_store.enqueue_removal(
        payload.endpoint_id,
        payload.artifact_name,
        payload.issuer,
        payload.artifact_id,
    )
    return {"task": task}


@app.post("/api/control/agent/heartbeat")
def control_agent_heartbeat(payload: AgentHeartbeatRequest, request: Request):
    _require_agent_key(request)
    endpoint_payload: Dict[str, Any] = {
        "id": payload.endpoint_id,
        "hostname": payload.hostname,
        "os_info": payload.os_info,
        "status": payload.status,
        "last_seen": datetime.utcnow().isoformat(),
    }
    for key in (
        "last_sync_started_at",
        "last_sync_completed_at",
        "last_sync_status",
        "last_sync_artifact_count",
        "last_sync_error",
        "sync_interval_seconds",
    ):
        value = getattr(payload, key)
        if value is not None:
            endpoint_payload[key] = value

    control_plane_store.upsert_endpoint(endpoint_payload)
    endpoint_row = control_plane_store.get_endpoint(payload.endpoint_id)
    return {
        "status": "ok",
        "last_sync_requested_at": endpoint_row.get("last_sync_requested_at") if endpoint_row else None,
        "inventory_refresh_pending": _inventory_refresh_pending(endpoint_row),
    }


@app.post("/api/control/agent/inventory")
def control_agent_inventory(payload: AgentInventorySyncRequest, request: Request):
    _require_agent_key(request)
    result = control_plane_store.sync_inventory(
        payload.endpoint_id,
        [artifact.model_dump() for artifact in payload.artifacts],
    )
    return {"status": "ok", **result}


@app.post("/api/control/agent/tasks/claim")
def control_agent_claim_task(payload: AgentTaskClaimRequest, request: Request):
    _require_agent_key(request)
    task = control_plane_store.claim_removal_task(
        payload.endpoint_id,
        payload.claimed_by or payload.endpoint_id,
        payload.lease_seconds,
    )
    return {"task": task}


@app.post("/api/control/agent/tasks/{task_id}/complete")
def control_agent_complete_task(task_id: str, payload: AgentTaskCompleteRequest, request: Request):
    _require_agent_key(request)
    control_plane_store.complete_task(task_id, payload.lease_token, payload.status, payload.log_output, payload.result_summary)
    return {"status": "ok"}


@app.post("/api/control/agent/tasks/{task_id}/events")
def control_agent_task_event(task_id: str, payload: AgentTaskEventRequest, request: Request):
    _require_agent_key(request)
    event = control_plane_store.record_task_event(task_id, payload.event_type, payload.payload)
    return {"status": "ok", "event": event}
