from datetime import datetime, timezone

from src.agent.collectors.base import RawDiscoveryRecord
from src.agent.intelligence.inventory import _build_software_pairs


def make_record(
    *,
    name: str,
    install_type_hint: str,
    raw_path: str | None,
    raw_metadata: dict | None = None,
    version: str | None = None,
) -> RawDiscoveryRecord:
    return RawDiscoveryRecord(
        collector_id="test",
        device_id="local",
        platform="linux",
        raw_name=name,
        raw_version=version,
        raw_path=raw_path,
        install_type_hint=install_type_hint,
        raw_metadata=raw_metadata or {},
        collected_at=datetime.now(timezone.utc),
    )


def main() -> None:
    records = [
        make_record(
            name="@openai/codex",
            install_type_hint="npm_package",
            raw_path="/home/vi/.npm-global/lib/node_modules/@openai/codex",
            raw_metadata={
                "package_name": "@openai/codex",
                "bin_names": ["codex"],
                "bin_paths": {"codex": "/home/vi/.npm-global/bin/codex"},
            },
            version="0.117.0",
        ),
        make_record(
            name="codex",
            install_type_hint="portable_binary",
            raw_path="/home/vi/.npm-global/bin/codex",
            raw_metadata={"uid": 1000, "real_path": "/home/vi/.npm-global/bin/codex"},
        ),
        make_record(
            name="claude",
            install_type_hint="portable_binary",
            raw_path="/home/vi/.local/bin/claude",
            raw_metadata={"uid": 1000, "real_path": "/home/vi/.local/bin/claude"},
        ),
        make_record(
            name="opencode",
            install_type_hint="portable_binary",
            raw_path="/home/vi/.opencode/bin/opencode",
            raw_metadata={"uid": 1000, "real_path": "/home/vi/.opencode/bin/opencode"},
        ),
    ]

    artifacts, _ = _build_software_pairs(records)
    by_name = {artifact.name: artifact for artifact in artifacts}

    npm_tool = by_name["@openai/codex"]
    assert npm_tool.artifact_role == "tool"
    assert npm_tool.install_scope == "user"
    assert npm_tool.owner_user == "vi"

    codex_binary = by_name["codex"]
    assert codex_binary.owner_artifact_id == npm_tool.artifact_id
    assert codex_binary.artifact_role == "component"

    claude = by_name["claude"]
    assert claude.artifact_role == "tool"
    assert claude.install_scope == "user"
    assert claude.owner_artifact_id is None

    opencode = by_name["opencode"]
    assert opencode.artifact_role == "tool"
    assert opencode.install_scope == "user"
    assert opencode.owner_artifact_id is None

    print("inventory tool mapping ok")


if __name__ == "__main__":
    main()
