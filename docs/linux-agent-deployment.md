# Linux Agent Deployment Runbook

This document is the operational runbook for building, packaging, deploying, upgrading, and troubleshooting the packaged ISRA Linux agent.

Use this when:
- building the agent package locally
- copying the package to a Linux VM
- installing or upgrading the agent on Oracle Linux / RHEL-family systems
- installing or upgrading the agent on Debian / Ubuntu systems
- verifying that the agent is syncing inventory to the control plane
- debugging inventory, logging, service, or connectivity problems on a VM

This runbook assumes the control plane and dashboard are already deployed:
- Railway hosts the control plane
- Vercel hosts the dashboard
- Supabase is configured and reachable

## 1. Deployment Model

The recommended production path is the packaged Linux agent:

- build locally from this repo
- generate a native Linux package
- copy that package to the target machine
- install it with the system package manager
- configure `/etc/isra-agent.env`
- run it as `systemd` service `isra-agent`

Packaged agent layout:

- binary: `/usr/bin/isra-agent`
- config: `/etc/isra-agent.env`
- example config: `/etc/isra-agent.env.example`
- service: `isra-agent`
- state dir: `/var/lib/isra`
- machine id: `/var/lib/isra/machine_id`

## 2. Supported Targets

Packaged outputs currently supported:

- Oracle / RHEL / Rocky / Alma / compatible: `.rpm`
- Debian / Ubuntu: `.deb`

Architectures currently supported by local build scripts:

- `amd64`
- `arm64`

## 3. Prerequisites

Before deploying the agent to any VM, confirm:

- the VM can reach `https://isra-production.up.railway.app`
- the VM can resolve DNS correctly
- outbound HTTPS is allowed
- you have the agent shared key
- you know the correct SSH username and key for the VM

Required config values:

```env
CONTROL_PLANE_URL=https://isra-production.up.railway.app
ISRA_AGENT_SHARED_KEY=...
ISRA_SYNC_INTERVAL_SECONDS=30
ISRA_TASK_POLL_SECONDS=2
ISRA_MACHINE_ID_FILE=/var/lib/isra/machine_id
ISRA_SUPABASE_TIMEOUT_SECONDS=120
```

## 4. Build The Agent Package Locally

All build commands below are run on your local machine inside this repo.

### 4.1 Initial Local Build Setup

```bash
cd ~/Documents/AGI_Removal_Agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-build.txt
```

Install `nfpm` locally for packaging:

```bash
NFPM_VERSION=2.41.3
curl -fsSL -o /tmp/nfpm.tar.gz "https://github.com/goreleaser/nfpm/releases/download/v${NFPM_VERSION}/nfpm_${NFPM_VERSION}_Linux_x86_64.tar.gz"
tar -xzf /tmp/nfpm.tar.gz -C /tmp nfpm
```

### 4.2 Build Oracle / RHEL / Rocky / Alma RPM

Example build:

```bash
cd ~/Documents/AGI_Removal_Agent
source .venv/bin/activate
PATH="/tmp:$PATH" PYTHON_BIN="$PWD/.venv/bin/python" scripts/build-agent-package.sh rpm amd64 0.1.4
```

Expected output:

```bash
dist/packages/0.1.4/isra-agent-0.1.4-1.x86_64.rpm
```

### 4.3 Build Debian / Ubuntu DEB

Example build:

```bash
cd ~/Documents/AGI_Removal_Agent
source .venv/bin/activate
PATH="/tmp:$PATH" PYTHON_BIN="$PWD/.venv/bin/python" scripts/build-agent-package.sh deb amd64 0.1.4
```

Expected output:

```bash
dist/packages/0.1.4/isra-agent_0.1.4_amd64.deb
```

## 5. Copy The Package To The VM

Use `scp` from your local machine, not from the target VM.

### 5.1 Oracle / RHEL-family VM

```bash
cd ~/Documents/AGI_Removal_Agent
scp -i ~/Downloads/oracle_linux.pem dist/packages/0.1.4/isra-agent-0.1.4-1.x86_64.rpm ec2-user@<VM_IP>:~
```

### 5.2 Debian / Ubuntu VM

```bash
cd ~/Documents/AGI_Removal_Agent
scp -i ~/Downloads/<your-key>.pem dist/packages/0.1.4/isra-agent_0.1.4_amd64.deb <user>@<VM_IP>:~
```

## 6. Install On Oracle / RHEL / Rocky / Alma

SSH into the VM:

```bash
ssh -i ~/Downloads/oracle_linux.pem ec2-user@<VM_IP>
```

Install or upgrade:

```bash
sudo rpm -Uvh ~/isra-agent-0.1.4-1.x86_64.rpm
```

Configure the agent:

```bash
sudoedit /etc/isra-agent.env
```

Recommended contents:

```env
CONTROL_PLANE_URL=https://isra-production.up.railway.app
ISRA_AGENT_SHARED_KEY=YOUR_AGENT_SHARED_KEY
ISRA_SYNC_INTERVAL_SECONDS=30
ISRA_TASK_POLL_SECONDS=2
ISRA_MACHINE_ID_FILE=/var/lib/isra/machine_id
ISRA_SUPABASE_TIMEOUT_SECONDS=120
```

Then start the service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now isra-agent
```

## 7. Install On Debian / Ubuntu

SSH into the VM:

```bash
ssh -i ~/Downloads/<your-key>.pem <user>@<VM_IP>
```

Install or upgrade:

```bash
sudo dpkg -i ~/isra-agent_0.1.4_amd64.deb
```

Configure:

```bash
sudoedit /etc/isra-agent.env
```

Use the same env content as above, then start:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now isra-agent
```

## 8. Verify The Agent

### 8.1 Service Health

```bash
sudo systemctl status isra-agent --no-pager
```

### 8.2 Live Logs

```bash
sudo journalctl -u isra-agent -f
```

Healthy output looks like:

```text
🚀 ISRA Agent Entry Point Active
[SYNC] Background edge telemetry daemons are active and connected to the control plane.
[SYNC] Starting inventory scan for endpoint ...
[SYNC] Prepared 592 inventory artifacts.
[SYNC] Inventory sync complete: {'status': 'ok', 'present': 592, 'removed': 0}
[SYNC] Heartbeat complete. Next scheduled sync in 30 seconds.
```

### 8.3 Dashboard Verification

After the service is up:

1. open the Vercel dashboard
2. go to `Fleet`
3. verify the endpoint appears
4. go to `Installed software`
5. use the new `Device` filter to select that endpoint only
6. confirm inventory appears
7. go to `Logs`
8. use the `Device` filter there to see removal history for that endpoint only

## 9. Upgrade The Agent

Build a new package locally with a higher version:

```bash
PATH="/tmp:$PATH" PYTHON_BIN="$PWD/.venv/bin/python" scripts/build-agent-package.sh rpm amd64 0.1.5
```

Copy it to the VM and install with `rpm -Uvh` or `dpkg -i`.

Then:

```bash
sudo systemctl daemon-reload
sudo systemctl restart isra-agent
sudo journalctl -u isra-agent -n 100 --no-pager
```

## 10. Oracle Linux VM Troubleshooting

This section covers the problems most likely to happen on a newly provisioned Oracle Linux VM.

### 10.1 Problem: Package copied incorrectly

Symptom:

```text
scp: stat local "...rpm": No such file or directory
```

Cause:
- you ran `scp` on the remote VM
- or the local package build did not actually produce the RPM

Fix:

Run on your local machine:

```bash
find dist/packages -maxdepth 3 -type f
```

Then copy with the correct SSH key:

```bash
scp -i ~/Downloads/oracle_linux.pem dist/packages/<version>/isra-agent-<version>-1.x86_64.rpm ec2-user@<VM_IP>:~
```

### 10.2 Problem: Service starts but no `[SYNC]` logs appear

Check the service:

```bash
sudo systemctl status isra-agent --no-pager
```

Check recent logs:

```bash
sudo journalctl -u isra-agent -n 100 --no-pager
```

If only `🚀 ISRA Agent Entry Point Active` appears, restart once:

```bash
sudo systemctl restart isra-agent
sudo journalctl -u isra-agent -f
```

Current packaged builds also set unbuffered output so `[SYNC]` lines should show in `journalctl`.

### 10.3 Problem: Agent runs but inventory is `0`

First verify host tools directly:

```bash
sudo /usr/bin/rpm -qa --queryformat '%{NAME}\t%{VERSION}-%{RELEASE}\n' | head
sudo env -i PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 LC_ALL=C.UTF-8 /usr/bin/rpm -qa --queryformat '%{NAME}\t%{VERSION}-%{RELEASE}\n' | head
sudo env -i PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 LC_ALL=C.UTF-8 /usr/bin/systemctl list-units --type=service --state=loaded --no-pager --no-legend --plain | head
```

If those work, run the packaged binary manually in the foreground:

```bash
sudo systemctl stop isra-agent
sudo bash -lc 'export LANG=C.UTF-8 LC_ALL=C.UTF-8; set -a; source /etc/isra-agent.env; set +a; /usr/bin/isra-agent'
```

Healthy foreground output:

```text
[SYNC] Prepared 592 inventory artifacts.
```

If the foreground run works but `systemd` does not, reinstall the latest RPM and restart the service.

### 10.4 Problem: Need to inspect the packaged process environment

Find the worker PID:

```bash
pgrep -af isra-agent
```

Inspect the worker environment:

```bash
sudo sh -c 'tr "\0" "\n" < /proc/<worker-pid>/environ | egrep "^(PATH|LANG|LC_ALL|LD_LIBRARY_PATH|LD_LIBRARY_PATH_ORIG|PYTHONHOME|PYTHONPATH|_PYI|_MEI)"'
```

### 10.5 Problem: Temporary systemd override left behind

If you added `/etc/systemd/system/isra-agent.service.d/override.conf` during debugging, remove it after confirming the latest packaged build works:

```bash
sudo rm -f /etc/systemd/system/isra-agent.service.d/override.conf
sudo systemctl daemon-reload
sudo systemctl restart isra-agent
```

### 10.6 Problem: DNS or Railway resolution errors

Symptom:

```text
Failed to resolve 'isra-production.up.railway.app'
```

Check health:

```bash
curl https://isra-production.up.railway.app/health
```

If resolution is flaky, fix DNS on the VM before debugging ISRA logic.

### 10.7 Problem: Manual editing left old editor processes behind

Clean up stuck editor processes:

```bash
sudo pkill -f 'sudoedit /etc/isra-agent.env' || true
sudo pkill -f '/usr/libexec/vi /var/tmp/isra-agent' || true
```

## 11. Manual Binary Test Procedure

Use this when you need to prove whether the issue is:
- the packaged binary itself
- the `systemd` service wrapper
- or the VM environment

Foreground test:

```bash
sudo systemctl stop isra-agent
sudo bash -lc 'export LANG=C.UTF-8 LC_ALL=C.UTF-8; set -a; source /etc/isra-agent.env; set +a; /usr/bin/isra-agent'
```

Watch for:

- package collector failures
- service collector failures
- connection errors to Railway
- nonzero inventory count

Stop with `Ctrl+C`, then restore service:

```bash
sudo systemctl start isra-agent
```

## 12. Common Operational Commands

### Agent service

```bash
sudo systemctl status isra-agent --no-pager
sudo systemctl restart isra-agent
sudo systemctl stop isra-agent
sudo journalctl -u isra-agent -f
sudo journalctl -u isra-agent -n 100 --no-pager
```

### Package files

```bash
find dist/packages -maxdepth 3 -type f
ls -lah dist/packages/<version>/
```

### Endpoint verification

```bash
curl https://isra-production.up.railway.app/health
```

## 13. Dashboard Behavior

Current dashboard capabilities:

- `Fleet` shows all registered endpoints
- `Installed software` now has a `Device` selector for endpoint-scoped inventory
- `Logs` now has a `Device` selector for endpoint-scoped removal history

This means you can inspect one endpoint at a time without mixing inventory or jobs across machines.

## 14. Recommended Deployment Flow

For each new VM:

1. build the package locally
2. copy the package to the VM with `scp`
3. install the package
4. configure `/etc/isra-agent.env`
5. start `isra-agent`
6. watch `journalctl -u isra-agent -f`
7. verify the endpoint appears in the dashboard
8. use the `Device` filter in `Installed software` and `Logs`
9. test one disposable install and one removal

That is the supported production path.
