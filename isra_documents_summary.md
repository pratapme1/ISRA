# ISRA Documentation Summary

Based on the three documents in the project (`device_agent_conversation_summary.md`, `intelligent_software_removal_agent_spec.md`, and `ISRA_claude_code_spec.md`), here is a comprehensive summary of the Intelligent Software Removal Agent (ISRA) project.

## 1. Evolution of the Concept (`device_agent_conversation_summary.md`)
This document outlines how the project idea originated and evolved.
* **The Problem:** Traditional enterprise tools (SAM, VM, EDR) only see fragments of what's on a device (e.g., registered apps). They miss portable binaries, scripts, orphaned remnants, user-local installs, and active persistence mechanisms.
* **The Vision:** An intelligent, on-device agent (acting as a "device copilot" or "software-health agent") that goes beyond mere inventory. It observes device state, understands what software is present (across all its hidden forms), uncovers the cause of device slowness or app crashes, and can safely take bounded autonomous actions to remediate issues.
* **Hybrid Architecture:** The strategy relies on a local agent for time-sensitive, rich contextual observation and immediate low-risk action, paired with a cloud backend for fleet analytics, policy, and human approvals.

## 2. High-Level Product Specifications (`intelligent_software_removal_agent_spec.md`)
This document formally defines the product and its boundaries.
* **Core Definition:** An on-device and centrally governed system targeting Windows Server and Linux servers initially. It handles a 9-step lifecycle: Discover, Normalize, Classify, Assess, Plan, Execute, Verify, Recover, and Audit.
* **Design Principles:** 
    * **Rules First:** Deterministic logic handles safety and discovery; AI is reserved for ambiguous classification, explanations, and recommendations.
    * **Safe by Default:** The agent recommends or escalates if uncertain.
    * **Workflow, Not Command:** Removal isn't just "delete file"—it's a process of stopping services, removing persistence, uninstalling, and cleaning remnants.
* **Classification:** Software is classified by install type (e.g., MSI, portable, remnant) and role (e.g., primary app, helper, updater). It introduces a strict safety policy ranging from Level 0 (Observe Only) to Level 4 (Approval Required).

## 3. Detailed Build Specification (`ISRA_claude_code_spec.md`)
This massive (100KB+) document serves as the authoritative, deeply technical "v2.0" blueprint for implementing the agent.
* **Artifact Graph Model:** Instead of flat records, the system models an entire graph containing `SoftwareArtifact`, `ServiceArtifact`, `PersistenceArtifact`, `UsageEvidence`, and `ArtifactRelationship`. This maps how a scheduled task connects to a binary, which connects to a remnant folder.
* **Database Schema:** Provides exact SQLite schema definitions for the local agent (tables like `software_artifacts`, `removal_plans`, `policy_decisions`) and PostgreSQL schemas for the central fleet-management backend.
* **Collector Architecture:** Specifies the exact Python abstract classes (`Collector`) and concrete implementations required for Windows (e.g., registry, WMI, PowerShell, Task Scheduler) and Linux (e.g., dpkg, rpm, systemd, cron).
* **Execution & Verification:** Details the structures for `RemovalPlan` and `RemovalExecution`. It prescribes exactly how to verify removal (e.g., checking if the binary is absent, service is gone, and process is not running) and how to handle and record partial failures as a first-class state.

## Conclusion
The project has moved from a conceptual discussion about missing device visibility to a highly rigorous, enterprise-grade specification for an autonomous, safety-gated agent. The agent does not simply delete files; it intelligently unwinds software artifacts across their entire lifecycle—from discovery and classification to safe removal and verifiable cleanup.
