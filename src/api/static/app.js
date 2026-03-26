const inventoryBody = document.getElementById('inventory-body');
const searchFilter = document.getElementById('inventory-search');
const btnRefresh = document.getElementById('btn-refresh');
const metricTotal = document.getElementById('metric-total');
const metricProtected = document.getElementById('metric-protected');
const metricHigh = document.getElementById('metric-high');

const artifactGrid = document.getElementById('artifact-grid');
const statusPanel = document.getElementById('status-panel');
const statusText = document.getElementById('status-text');

let globalInventory = [];

function showStatus(message, isError = false) {
    statusPanel.classList.remove('hidden');
    statusPanel.className = `status-panel ${isError ? 'error' : ''}`;
    statusText.innerText = message;
}

async function loadInventory() {
    btnRefresh.disabled = true;
    showStatus("Executing global structural sweep across all local telemetry sensors...");
    inventoryBody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding: 4rem; color: var(--accent-blue); font-weight: 500;">Scanning filesystem and active memory grids...</td></tr>`;
    
    try {
        const res = await fetch('/api/inventory');
        const data = await res.json();
        
        if (data.status === 'success') {
            globalInventory = data.artifacts;
            updateMetrics(globalInventory);
            renderTable(globalInventory);
            statusPanel.classList.add('hidden');
        }
    } catch (err) {
        showStatus(`Connection breakdown: ${err.message}`, true);
    }
    btnRefresh.disabled = false;
}

function updateMetrics(data) {
    metricTotal.innerText = data.length;
    metricProtected.innerText = data.filter(d => d.decision === 'protected').length;
    metricHigh.innerText = data.filter(d => d.risk_level === 'high').length;
}

function renderTable(data) {
    inventoryBody.innerHTML = '';
    
    if (data.length === 0) {
       inventoryBody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding: 3rem; color: var(--text-muted);">No artifacts match parameters.</td></tr>`;
       return;
    }

    const badgeMap = {
        'protected': { label: 'Protected Core', class: 'dangerous' },
        'requires_approval': { label: 'Review Required', class: 'medium' },
        'auto_safe': { label: 'Safe For Purge', class: 'safe' }
    };

    data.forEach(sw => {
        const row = document.createElement('tr');
        const badgeInfo = badgeMap[sw.decision] || { label: sw.decision, class: 'medium' };
        
        row.innerHTML = `
            <td style="font-weight: 600;">${sw.name}</td>
            <td><span style="background: rgba(255,255,255,0.05); padding: 0.3rem 0.6rem; border-radius: 4px; font-size: 0.8rem; border: 1px solid rgba(255,255,255,0.05);">${sw.install_type}</span></td>
            <td style="color: ${sw.risk_level === 'high' ? 'var(--accent-red)' : sw.risk_level === 'medium' ? '#f59e0b' : 'var(--accent-green)'}; font-weight: 600;">${sw.risk_level.toUpperCase()}</td>
            <td><span class="badge ${badgeInfo.class}" style="margin-top: 0; padding: 0.3rem 0.6rem;">${badgeInfo.label}</span></td>
            <td><button class="btn info" style="padding: 0.4rem 0.8rem; font-size: 0.8rem; box-shadow: none;">Examine Target</button></td>
        `;
        
        const evalBtn = row.querySelector('.btn');
        evalBtn.addEventListener('click', () => {
            // Close any currently open inline cards
            document.querySelectorAll('.inline-card-row').forEach(el => el.remove());
            
            const detailRow = document.createElement('tr');
            detailRow.className = 'inline-card-row';
            detailRow.innerHTML = `<td colspan="5" style="padding: 1.5rem 2rem; background: rgba(0,0,0,0.3); border-bottom: 2px solid var(--glass-border); box-shadow: inset 0 5px 15px rgba(0,0,0,0.4);"><div class="inline-container"></div></td>`;
            
            row.after(detailRow);
            const container = detailRow.querySelector('.inline-container');
            
            renderCard(sw, container, detailRow);
            setTimeout(() => detailRow.scrollIntoView({behavior: "smooth", block: "center"}), 50);
        });
        
        inventoryBody.appendChild(row);
    });
}

searchFilter.addEventListener('input', (e) => {
    const term = e.target.value.toLowerCase();
    const filtered = globalInventory.filter(sw => sw.name.toLowerCase().includes(term) || sw.install_type.toLowerCase().includes(term));
    renderTable(filtered);
});

btnRefresh.addEventListener('click', loadInventory);

const btnPurgeGlobal = document.getElementById('btn-purge-global');
if (btnPurgeGlobal) {
    btnPurgeGlobal.addEventListener('click', async () => {
        btnPurgeGlobal.disabled = true;
        showStatus("Executing OS-wide global orphan annihilation sequence...");
        try {
            const res = await fetch('/api/system/autoremove', { method: 'POST' });
            const data = await res.json();
            if (data.status === 'success') {
                showStatus(data.message);
                setTimeout(loadInventory, 1500);
            } else {
                showStatus(`Annihilation fault: ${data.message}`, true);
            }
        } catch (err) {
            showStatus(`API Blocked: ${err.message}`, true);
        }
        btnPurgeGlobal.disabled = false;
    });
}

// Auto-boot on load
loadInventory();

function renderCard(sw, container = null, detailRow = null) {
    const badgeMap = {
        'protected': { label: 'Protected Core Component', class: 'dangerous' },
        'requires_approval': { label: 'Review Required Before Mutilating', class: 'medium' },
        'auto_safe': { label: 'Safe For Purge', class: 'safe' }
    };
    
    const card = document.createElement('div');
    card.className = 'card';
    card.style.gridColumn = '1 / -1'; 
    card.style.position = 'relative';
    const badgeInfo = badgeMap[sw.decision] || { label: sw.decision, class: 'medium' };
    
    card.innerHTML = `
        <button class="btn-close-modal" style="position: absolute; top: 1.5rem; right: 2rem; background: transparent; border: none; color: var(--text-muted); font-size: 2.5rem; cursor: pointer; line-height: 1; padding: 0.5rem; transition: color 0.2s;" onmouseover="this.style.color='var(--accent-red)'" onmouseout="this.style.color='var(--text-muted)'">&times;</button>
        <h3 style="padding-right: 3rem;">[ID: ${sw.artifact_id}] ${sw.name}</h3>
        <p style="margin-top: 0.5rem; margin-bottom: 0.8rem;">Telemetry: ${sw.install_type} | Threat: ${sw.risk_level.toUpperCase()}</p>
        <span class="badge ${badgeInfo.class}">${badgeInfo.label}</span>
        
        <div class="ai-insight hidden" id="ai-insight-block" style="display: none; margin-top: 1.5rem; padding: 1.2rem; background: rgba(56, 189, 248, 0.08); border-left: 3px solid var(--accent-blue); border-radius: 6px; font-size: 0.9rem; line-height: 1.6; color: #e1e7ef; opacity: 0; transition: opacity 0.5s ease;">
            <strong style="color: var(--accent-blue); display: block; margin-bottom: 0.5rem; letter-spacing: 1px; font-size: 0.75rem;">[AI FORENSIC ANALYSIS]</strong>
            <span id="ai-insight-text"></span>
        </div>

        <div style="margin-top: 1.5rem; display: flex; gap: 0.8rem; flex-wrap: wrap;">
            <button class="btn info" id="btn-card-ai">Generate AI Forensics</button>
            <button class="btn danger" id="btn-card-remove">Live Destruct Action</button>
        </div>
        
        <div id="card-progress" class="progress-container">
            <div class="progress-phase-text" id="phase-text">Initializing parameters...</div>
            <div class="progress-track"><div class="progress-fill" id="phase-fill"></div></div>
        </div>

        <div id="card-log" style="display: none; margin-top: 1.5rem; font-family: monospace; font-size: 0.85rem; background: rgba(0,0,0,0.6); border: 1px solid rgba(255,255,255,0.1); padding: 1.2rem; border-radius: 8px; max-height: 300px; overflow-y: auto; color: #7ee787; line-height: 1.5;"></div>
    `;
    
    if (container) {
        container.appendChild(card);
    } else {
        artifactGrid.appendChild(card);
    }
    
    const btnAi = card.querySelector('#btn-card-ai');
    const btnRemove = card.querySelector('#btn-card-remove');
    const btnClose = card.querySelector('.btn-close-modal');
    
    const logBox = card.querySelector('#card-log');
    const progBox = card.querySelector('#card-progress');
    const phaseText = card.querySelector('#phase-text');
    const phaseFill = card.querySelector('#phase-fill');
    const aiInsightBlock = card.querySelector('#ai-insight-block');
    const aiInsightText = card.querySelector('#ai-insight-text');
    
    function logMessage(line) {
        logBox.style.display = 'block';
        logBox.innerText += `-> ${line}\n`;
        logBox.scrollTop = logBox.scrollHeight;
    }

    btnAi.addEventListener('click', async () => {
        btnAi.disabled = true;
        btnAi.innerText = "Querying OpenRouter AI...";
        try {
            const res = await fetch('/api/ai-insight', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    name: sw.name,
                    install_type: sw.install_type,
                    risk_level: sw.risk_level,
                    decision: sw.decision
                })
            });
            const data = await res.json();
            btnAi.style.display = 'none';
            
            if (data.status === 'error') {
                aiInsightText.innerText = `[INTELLIGENCE OFFLINE]: ${data.message}`;
                aiInsightText.style.color = 'var(--accent-red)';
            } else {
                aiInsightText.innerText = data.ai_summary;
                aiInsightText.style.color = '';
            }
            
            aiInsightBlock.style.display = 'block';
            setTimeout(() => aiInsightBlock.style.opacity = '1', 50);
            
        } catch (err) {
            btnAi.innerText = "AI Offline";
        }
    });

    const phases = [
        "Analyzing target architecture dependencies...",
        "Evaluating OS persistence hooks...",
        "Bypassing runtime stability constraints...",
        "Extracting artifact payload sequences...",
        "Executing localized destruction...",
        "Awaiting subprocess exit verification..."
    ];

    btnRemove.addEventListener('click', async () => {
        btnRemove.disabled = true; btnAi.disabled = true;
        progBox.style.display = 'block'; logBox.style.display = 'none'; logBox.innerText = '';
        
        let phaseIdx = 0; phaseFill.style.width = '5%'; phaseText.innerText = phases[0];
        const progressInterval = setInterval(() => {
            if (phaseIdx < phases.length - 1) {
                phaseIdx++; phaseText.innerText = phases[phaseIdx]; phaseFill.style.width = `${20 + (phaseIdx * 15)}%`;
            }
        }, 800);
        
        try {
            const res = await fetch(`/api/remove/${sw.name}`, { method: 'POST' });
            const data = await res.json();
            clearInterval(progressInterval);
            phaseFill.style.width = '100%'; phaseText.innerText = "Execution Concluded.";
            phaseText.style.color = data.status === 'success' ? 'var(--accent-green)' : 'var(--accent-red)';
            
            setTimeout(() => {
                progBox.style.display = 'none';
                if (data.status === 'success') {
                    logMessage(`[✓] ${data.final_outcome}`);
                    data.log.forEach(record => logMessage(`  [${record.status}] CMD: ${record.command}\n  SYS_OUT: ${record.stdout || record.stderr || 'none'}`));
                } else {
                    logMessage(`[X] DESTRUCTION ABORTED: ${data.message}`);
                }
            }, 600); 
        } catch (err) {
            clearInterval(progressInterval);
            phaseFill.style.backgroundColor = 'var(--accent-red)'; phaseText.innerText = "CRITICAL FAILURE.";
            logMessage(`[X] API FAULT: ${err.message}`);
        }
        btnAi.disabled = false;
    });

    btnClose.addEventListener('click', () => {
        if (detailRow) {
            detailRow.remove();
        } else {
            artifactGrid.classList.add('hidden');
            setTimeout(() => { artifactGrid.innerHTML = ''; }, 300);
        }
    });
}
