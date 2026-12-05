// AI Kitchen Global Navigation & Operational Helpers
// Powers interactive kitchen/branch switching, health monitoring, and rapid floor modals.

async function ensureKitchenId() {
    let id = localStorage.getItem("kitchen_id");
    if (id) return id;

    try {
        const res = await fetch('/api/kitchen/', { cache: 'no-store' });
        const data = await res.json();
        if (data.success && data.kitchens && data.kitchens.length > 0) {
            id = String(data.kitchens[0].id);
            localStorage.setItem('kitchen_id', id);
            return id;
        }
    } catch (e) {
        console.error('Failed to resolve active kitchen:', e);
    }
    return null;
}

function formatBrandName(name) {
    if (!name) return 'Smart Kitchen';
    const trimmed = String(name).trim();
    if (trimmed.toLowerCase().includes('kitchen') || trimmed.toLowerCase().includes('bistro') || trimmed.toLowerCase().includes('trattoria')) {
        return trimmed.charAt(0).toUpperCase() + trimmed.slice(1);
    }
    return (trimmed.charAt(0).toUpperCase() + trimmed.slice(1)) + "'s Kitchen";
}

async function updateGlobalNavIdentity() {
    const navKitchenEl = document.getElementById('navKitchenName');
    const navHealthEl = document.getElementById('navHealthValue');
    const headerTitleEl = document.getElementById('kitchenName');
    const headerBranchBadge = document.getElementById('kitchenBranchBadge');

    const kId = await ensureKitchenId();
    if (!kId) {
        if (navKitchenEl) navKitchenEl.textContent = 'Select Kitchen';
        return;
    }

    try {
        const [kitchenRes, healthRes] = await Promise.allSettled([
            fetch(`/api/kitchen/${kId}`, { cache: 'no-store' }),
            fetch(`/api/health-score/kitchen/${kId}`, { cache: 'no-store' })
        ]);

        if (kitchenRes.status === 'fulfilled') {
            const kData = await kitchenRes.value.json();
            if (kData.success && kData.kitchen) {
                const formatted = formatBrandName(kData.kitchen.name);
                if (navKitchenEl) navKitchenEl.textContent = formatted;
                if (headerTitleEl) headerTitleEl.textContent = formatted;
                if (headerBranchBadge) headerBranchBadge.textContent = `Branch: Hub #${kId}`;
            }
        }

        if (healthRes.status === 'fulfilled') {
            const hData = await healthRes.value.json();
            if (hData.success && hData.health_score) {
                const score = Math.round(hData.health_score.overall_score || 85);
                if (navHealthEl) navHealthEl.textContent = `${score}%`;
                const pill = document.getElementById('navHealthPill');
                if (pill) {
                    if (score >= 80) {
                        pill.style.background = 'rgba(16, 185, 129, 0.12)';
                        pill.style.color = '#047857';
                        pill.style.borderColor = 'rgba(16, 185, 129, 0.35)';
                    } else if (score >= 60) {
                        pill.style.background = 'rgba(245, 158, 11, 0.12)';
                        pill.style.color = '#b45309';
                        pill.style.borderColor = 'rgba(245, 158, 11, 0.35)';
                    } else {
                        pill.style.background = 'rgba(220, 38, 38, 0.12)';
                        pill.style.color = '#dc2626';
                        pill.style.borderColor = 'rgba(220, 38, 38, 0.35)';
                    }
                }
            }
        }
    } catch (err) {
        console.error('Nav identity sync error:', err);
    }
}

// -------------------------------------------------------------
// Interactive Kitchen & Branch Switcher Modal
// -------------------------------------------------------------
async function openKitchenSwitcherModal() {
    let modal = document.getElementById('kitchenSwitcherModal');
    if (!modal) {
        modal = document.createElement('div');
        modal.id = 'kitchenSwitcherModal';
        modal.className = 'app-modal-backdrop';
        modal.innerHTML = `
            <div class="app-modal-dialog">
                <div class="app-modal-header">
                    <h3>📍 Switch Active Kitchen / Branch</h3>
                    <button class="app-modal-close" onclick="closeKitchenSwitcherModal()">✕</button>
                </div>
                <div class="app-modal-body" id="kitchenSwitcherList">
                    <p style="text-align: center; padding: 20px;">Loading locations...</p>
                </div>
                <div class="app-modal-footer">
                    <a href="/kitchen-setup" class="btn btn-action-secondary" style="margin-right: auto;">➕ New Kitchen</a>
                    <button class="btn btn-action-secondary" onclick="closeKitchenSwitcherModal()">Cancel</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    }

    modal.style.display = 'flex';
    const currentId = localStorage.getItem('kitchen_id');
    const container = document.getElementById('kitchenSwitcherList');

    try {
        const res = await fetch('/api/kitchen/', { cache: 'no-store' });
        const data = await res.json();
        if (data.success && data.kitchens && data.kitchens.length > 0) {
            container.innerHTML = `
                <p style="margin: 0 0 12px; font-size: 0.88rem; color: var(--text-muted);">
                    Select the operational kitchen to view real-time inventory, demand forecasts, and prep sheets:
                </p>
                <div style="display: flex; flex-direction: column; gap: 8px;">
                    ${data.kitchens.map(k => {
                        const isCurrent = String(k.id) === String(currentId);
                        return `
                            <div style="display: flex; align-items: center; justify-content: space-between; padding: 12px 16px; border-radius: 12px; border: 1.5px solid ${isCurrent ? '#10b981' : '#e2e8f0'}; background: ${isCurrent ? 'rgba(16, 185, 129, 0.08)' : '#ffffff'}; cursor: pointer; transition: all 0.15s ease;"
                                 onclick="selectActiveKitchen('${k.id}')">
                                <div>
                                    <div style="font-weight: 700; color: #0f172a; font-size: 0.95rem;">
                                        ${formatBrandName(k.name)}
                                    </div>
                                    <div style="font-size: 0.78rem; color: #64748b;">
                                        Branch ID: #${k.id} · Created ${k.created_at ? new Date(k.created_at).toLocaleDateString() : 'Active'}
                                    </div>
                                </div>
                                <div>
                                    ${isCurrent 
                                        ? `<span style="padding: 4px 10px; border-radius: 20px; font-size: 0.75rem; font-weight: 700; background: #10b981; color: #ffffff;">Active</span>`
                                        : `<button class="btn-switch-branch">Switch Here</button>`
                                    }
                                </div>
                            </div>
                        `;
                    }).join('')}
                </div>
            `;
        } else {
            container.innerHTML = `<p style="text-align: center; padding: 20px;">No kitchens configured yet. Click 'New Kitchen' below to start.</p>`;
        }
    } catch (e) {
        container.innerHTML = `<p style="color: red; padding: 20px;">Failed to load kitchens: ${e.message}</p>`;
    }
}

function selectActiveKitchen(id) {
    localStorage.setItem('kitchen_id', String(id));
    closeKitchenSwitcherModal();
    window.location.reload();
}

function closeKitchenSwitcherModal() {
    const modal = document.getElementById('kitchenSwitcherModal');
    if (modal) modal.style.display = 'none';
}

// -------------------------------------------------------------
// Interactive Kitchen Health Breakdown Modal
// -------------------------------------------------------------
async function openHealthScoreModal() {
    let modal = document.getElementById('healthScoreModal');
    if (!modal) {
        modal = document.createElement('div');
        modal.id = 'healthScoreModal';
        modal.className = 'app-modal-backdrop';
        modal.innerHTML = `
            <div class="app-modal-dialog" style="max-width: 600px;">
                <div class="app-modal-header">
                    <h3>🛡️ Kitchen Health & Food Safety Score</h3>
                    <button class="app-modal-close" onclick="closeHealthScoreModal()">✕</button>
                </div>
                <div class="app-modal-body" id="healthScoreBody">
                    <p style="text-align: center; padding: 20px;">Calculating score...</p>
                </div>
                <div class="app-modal-footer">
                    <button class="btn btn-action-primary" onclick="closeHealthScoreModal()">Got It</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    }

    modal.style.display = 'flex';
    const kId = await ensureKitchenId();
    const body = document.getElementById('healthScoreBody');

    try {
        const res = await fetch(`/api/health-score/kitchen/${kId}`, { cache: 'no-store' });
        const data = await res.json();
        if (data.success && data.health_score) {
            const h = data.health_score;
            const score = Math.round(h.overall_score || 85);
            body.innerHTML = `
                <div style="display: flex; align-items: center; justify-content: space-between; padding: 16px; border-radius: 14px; background: rgba(16, 185, 129, 0.08); border: 1px solid rgba(16, 185, 129, 0.25); margin-bottom: 20px;">
                    <div>
                        <div style="font-size: 0.85rem; font-weight: 700; color: #047857; text-transform: uppercase;">Overall Rating</div>
                        <div style="font-size: 2.2rem; font-weight: 800; color: #065f46; line-height: 1.1;">${score}/100</div>
                    </div>
                    <div style="text-align: right;">
                        <span style="font-size: 1.8rem; font-weight: 800; padding: 4px 16px; border-radius: 12px; background: #10b981; color: #ffffff;">Grade ${h.grade || 'A'}</span>
                    </div>
                </div>

                <h4 style="margin: 0 0 10px; font-size: 0.95rem; color: #0f172a;">Operational Breakdown</h4>
                <div style="display: flex; flex-direction: column; gap: 8px; margin-bottom: 20px;">
                    ${Object.entries(h.breakdown || {}).map(([key, val]) => `
                        <div style="display: flex; justify-content: space-between; align-items: center; font-size: 0.88rem; padding: 6px 0; border-bottom: 1px solid #f1f5f9;">
                            <span style="text-transform: capitalize; color: #475569;">${key.replace(/_/g, ' ')}</span>
                            <span style="font-weight: 700; color: #0f172a;">${Math.round(val)}%</span>
                        </div>
                    `).join('')}
                </div>

                <h4 style="margin: 0 0 10px; font-size: 0.95rem; color: #0f172a;">💡 AI Operational Recommendations</h4>
                <div style="background: #f8fafc; border-radius: 12px; padding: 14px; border: 1px solid #e2e8f0; font-size: 0.85rem; color: #334155; line-height: 1.5;">
                    ${(h.recommendations && h.recommendations.length > 0)
                        ? h.recommendations.map(r => `• ${r}`).join('<br>')
                        : '• Maintain current inventory turn rates and monitor expiration dates closely.'}
                </div>
            `;
        } else {
            body.innerHTML = `<p style="padding: 20px; text-align: center;">Unable to load health metrics.</p>`;
        }
    } catch (e) {
        body.innerHTML = `<p style="color: red; padding: 20px;">Error: ${e.message}</p>`;
    }
}

function closeHealthScoreModal() {
    const modal = document.getElementById('healthScoreModal');
    if (modal) modal.style.display = 'none';
}

// -------------------------------------------------------------
// Initialize on page load
// -------------------------------------------------------------
document.addEventListener('DOMContentLoaded', () => {
    updateGlobalNavIdentity();
});

window.ensureKitchenId = ensureKitchenId;
window.formatBrandName = formatBrandName;
window.openKitchenSwitcherModal = openKitchenSwitcherModal;
window.closeKitchenSwitcherModal = closeKitchenSwitcherModal;
window.selectActiveKitchen = selectActiveKitchen;
window.openHealthScoreModal = openHealthScoreModal;
window.closeHealthScoreModal = closeHealthScoreModal;
window.updateGlobalNavIdentity = updateGlobalNavIdentity;
