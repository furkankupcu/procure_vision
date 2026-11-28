/**
 * ProcureVision — Frontend JS
 * Drag & drop dosya yükleme, AI analiz tetikleme, dinamik güncelleme
 */

// ─── Yardımcılar ────────────────────────────────────────────────

/** HTML'e yazılacak metni kaçışla (AI çıktısı ve dosya adları güvenilir değildir). */
function escapeHtml(value) {
    return String(value ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

/** SVG sprite'tan ikon üret (templates/_icons.html). */
function icon(name, size = 16) {
    return `<svg class="icon" width="${size}" height="${size}" aria-hidden="true"><use href="#i-${name}"/></svg>`;
}

// ─── Tema & Menü ────────────────────────────────────────────────
function updateThemeLabel() {
    const label = document.querySelector('.theme-label');
    if (!label) return;
    const dark = document.documentElement.getAttribute('data-theme') === 'dark';
    label.textContent = dark ? 'Açık tema' : 'Koyu tema';
}

function toggleTheme() {
    const root = document.documentElement;
    const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    try { localStorage.setItem('pv-theme', next); } catch (e) { /* gizli mod vb. */ }
    updateThemeLabel();
}

function toggleSidebar(force) {
    const open = typeof force === 'boolean' ? force : !document.body.classList.contains('sidebar-open');
    document.body.classList.toggle('sidebar-open', open);
}

// ─── Süreç listesi: arama & durum filtresi ─────────────────────
function initProcessFilters() {
    const grid = document.getElementById('processGrid');
    const search = document.getElementById('processSearch');
    const filter = document.getElementById('statusFilter');
    if (!grid || !search || !filter) return;

    let status = 'all';
    const apply = () => {
        const q = search.value.trim().toLocaleLowerCase('tr-TR');
        let visible = 0;
        grid.querySelectorAll('.process-card').forEach(card => {
            const match = (status === 'all' || card.dataset.status === status)
                && (!q || card.dataset.name.includes(q));
            card.hidden = !match;
            if (match) visible++;
        });
        const empty = document.getElementById('emptyFilter');
        if (empty) empty.hidden = visible > 0;
    };

    search.addEventListener('input', apply);
    filter.querySelectorAll('.segmented-item').forEach(btn => {
        btn.addEventListener('click', () => {
            filter.querySelectorAll('.segmented-item').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            status = btn.dataset.status;
            apply();
        });
    });
}

document.addEventListener('DOMContentLoaded', () => {
    updateThemeLabel();
    initProcessFilters();
});

/** Yanıtı JSON olarak oku; sunucu HTML/boş döndürdüyse anlaşılır hata üret. */
async function readJson(response) {
    const text = await response.text();
    try {
        return text ? JSON.parse(text) : {};
    } catch {
        if (response.status === 504 || response.status === 502) {
            return { detail: 'Sunucu zaman aşımına uğradı. Daha az dosyayla tekrar deneyin.' };
        }
        return { detail: `Beklenmeyen sunucu yanıtı (HTTP ${response.status})` };
    }
}

// ─── Toast Notification ─────────────────────────────────────────
function showToast(message, type = 'info') {
    let container = document.querySelector('.toast-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'toast-container';
        document.body.appendChild(container);
    }

    const icons = { success: 'check-circle', error: 'x-circle', info: 'info', warning: 'alert' };
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.setAttribute('role', 'status');
    toast.innerHTML = `${icon(icons[type] || 'info', 18)}<span></span>`;
    toast.querySelector('span').textContent = message;
    container.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// ─── Drag & Drop Upload ─────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    const uploadZone = document.getElementById('uploadZone');
    const fileInput = document.getElementById('fileInput');

    if (!uploadZone || !fileInput) return;

    // Script birden fazla kez çalışırsa aynı listener'ları tekrar eklemeyi engelle.
    if (uploadZone.dataset.initialized === '1') return;
    uploadZone.dataset.initialized = '1';

    const openFilePicker = () => {
        const currentInput = document.getElementById('fileInput');
        if (currentInput && !currentInput.disabled) {
            currentInput.click();
        }
    };

    // Tıklama ile dosya seç
    uploadZone.addEventListener('click', openFilePicker);

    // Dosya seçildiğinde
    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            uploadFiles(e.target.files);
        }
    });

    // Drag events
    uploadZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadZone.classList.add('drag-over');
    });

    uploadZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        uploadZone.classList.remove('drag-over');
    });

    uploadZone.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadZone.classList.remove('drag-over');
        if (e.dataTransfer.files.length > 0) {
            uploadFiles(e.dataTransfer.files);
        }
    });

    // Tab switching
    initTabs();
});

// ─── File Upload ────────────────────────────────────────────────
async function uploadFiles(files) {
    if (typeof PROCESS_ID === 'undefined') return;

    const formData = new FormData();
    for (const file of files) {
        formData.append('files', file);
    }

    const uploadZone = document.getElementById('uploadZone');
    const uploadText = uploadZone?.querySelector('.upload-text');
    const uploadHint = uploadZone?.querySelector('.upload-hint');
    const fileInput = document.getElementById('fileInput');

    const originalText = uploadText ? uploadText.innerHTML : '';
    const originalHint = uploadHint ? uploadHint.textContent : '';

    if (uploadText) uploadText.textContent = 'Yükleniyor...';
    if (uploadHint) uploadHint.textContent = 'Lütfen bekleyin';
    if (fileInput) fileInput.disabled = true;

    try {
        const response = await fetch(`/api/upload/${PROCESS_ID}`, {
            method: 'POST',
            body: formData,
        });

        const data = await readJson(response);

        if (!response.ok) {
            throw new Error(data.detail || 'Yükleme hatası');
        }

        // Yüklenen dosyaları listeye ekle
        if (data.uploaded && data.uploaded.length > 0) {
            const fileList = document.getElementById('fileList');
            for (const f of data.uploaded) {
                const ext = f.filename.split('.').pop().toLowerCase();
                let fileIcon = `<span class="file-icon-pdf">${icon('file-text', 18)}</span>`;
                if (ext === 'xlsx') fileIcon = `<span class="file-icon-xlsx">${icon('file-sheet', 18)}</span>`;
                else if (ext === 'docx') fileIcon = `<span class="file-icon-docx">${icon('file', 18)}</span>`;

                const item = document.createElement('div');
                item.className = 'file-item';
                item.dataset.fileId = f.id;
                item.innerHTML = `
                    <div class="file-icon">${fileIcon}</div>
                    <div class="file-info">
                        <span class="file-name">${escapeHtml(f.filename)}</span>
                        <span class="file-size">${Number(f.char_count).toLocaleString('tr-TR')} karakter</span>
                    </div>
                    <button class="btn-icon" onclick="deleteFile(PROCESS_ID, this.closest('.file-item').dataset.fileId, this)" title="Sil">
                        ${icon('x', 16)}
                    </button>
                `;
                fileList.appendChild(item);
            }

            showToast(`${data.uploaded.length} dosya yüklendi`, 'success');

            // Analiz butonunu aktif et
            const analyzeBtn = document.getElementById('analyzeBtn');
            if (analyzeBtn) analyzeBtn.disabled = false;

            // Dosya sayısını güncelle
            updateFileCount(data.total_files);
        }

        // Hataları göster
        if (data.errors && data.errors.length > 0) {
            for (const err of data.errors) {
                showToast(err, 'error');
            }
        }

    } catch (error) {
        showToast(`Yükleme hatası: ${error.message}`, 'error');
    } finally {
        if (uploadText) uploadText.innerHTML = originalText;
        if (uploadHint) uploadHint.textContent = originalHint;
        if (fileInput) {
            fileInput.disabled = false;
            fileInput.value = '';
        }
    }
}

// ─── Delete File ────────────────────────────────────────────────
async function deleteFile(processId, fileId, btn) {
    if (!confirm('Bu dosyayı silmek istediğinize emin misiniz?')) return;

    try {
        const response = await fetch(`/api/file/${processId}/${fileId}`, {
            method: 'DELETE',
        });

        if (!response.ok) {
            const data = await readJson(response);
            throw new Error(data.detail || 'Silme hatası');
        }

        // DOM'dan kaldır
        const item = btn.closest('.file-item');
        if (item) {
            item.style.opacity = '0';
            item.style.transform = 'translateX(-20px)';
            setTimeout(() => {
                item.remove();
                const remaining = document.querySelectorAll('#fileList .file-item').length;
                updateFileCount(remaining);
                const analyzeBtn = document.getElementById('analyzeBtn');
                if (analyzeBtn) analyzeBtn.disabled = remaining === 0;
            }, 200);
        }

        showToast('Dosya silindi', 'info');

    } catch (error) {
        showToast(`Silme hatası: ${error.message}`, 'error');
    }
}

// ─── Start Analysis ─────────────────────────────────────────────
async function startAnalysis(processId) {
    const analyzeBtn = document.getElementById('analyzeBtn');
    const analyzeBtnText = document.getElementById('analyzeBtnText');
    const resultsContent = document.getElementById('resultsContent');

    // Butonu devre dışı bırak
    analyzeBtn.disabled = true;
    analyzeBtn.classList.add('is-loading');
    const originalBtnText = analyzeBtnText.textContent;
    analyzeBtnText.textContent = 'Analiz ediliyor...';

    // Sonuç panelini güncelle
    resultsContent.innerHTML = `
        <div class="analyzing-state">
            <div class="spinner"></div>
            <h3>Teklifler analiz ediliyor</h3>
            <p>Bu işlem dosya sayısına göre 30 saniye ile birkaç dakika arasında sürebilir.</p>
            <div class="progress-steps" id="progressSteps">
                <div class="step active">Dosyalar okunuyor</div>
                <div class="step">Veriler çıkarılıyor</div>
                <div class="step">Piyasa verileri toplanıyor</div>
                <div class="step">Firma güven analizi</div>
                <div class="step">Karşılaştırma raporu hazırlanıyor</div>
            </div>
        </div>
    `;

    // Simüle progress
    simulateProgress();

    try {
        const response = await fetch(`/api/analyze/${processId}`, {
            method: 'POST',
        });

        const data = await readJson(response);

        if (!response.ok) {
            throw new Error(data.detail || 'Analiz hatası');
        }

        showToast('Analiz tamamlandı!', 'success');

        // Sayfayı yenile (sonuçları göster)
        window.location.reload();

    } catch (error) {
        showToast(`Analiz hatası: ${error.message}`, 'error');
        analyzeBtn.disabled = false;
        analyzeBtn.classList.remove('is-loading');
        analyzeBtnText.textContent = originalBtnText;

        resultsContent.innerHTML = `
            <div class="empty-results is-error">
                <div class="empty-icon">${icon('x-circle', 28)}</div>
                <h3>Analiz tamamlanamadı</h3>
                <p>${escapeHtml(error.message)}</p>
                <p class="text-muted">API anahtarlarınızı kontrol edip tekrar deneyin.</p>
            </div>
        `;
    }
}

// ─── Progress Simulation ────────────────────────────────────────
function simulateProgress() {
    const steps = document.querySelectorAll('#progressSteps .step');
    if (!steps.length) return;

    let current = 0;
    const interval = setInterval(() => {
        if (current > 0 && current <= steps.length) {
            steps[current - 1].classList.remove('active');
            steps[current - 1].classList.add('done');
        }
        if (current < steps.length - 1) {
            steps[current].classList.add('active');
            current++;
        } else {
            clearInterval(interval);
        }
    }, 3000);
}

// ─── Delete Process ─────────────────────────────────────────────
async function deleteProcess(processId) {
    if (!confirm('Bu süreci silmek istediğinize emin misiniz? Bu işlem geri alınamaz.')) return;

    try {
        const response = await fetch(`/api/process/${processId}`, {
            method: 'DELETE',
        });

        if (!response.ok) {
            const data = await readJson(response);
            throw new Error(data.detail || 'Silme hatası');
        }

        window.location.href = '/';

    } catch (error) {
        showToast(`Silme hatası: ${error.message}`, 'error');
    }
}

// ─── Tab Switching ──────────────────────────────────────────────
function initTabs() {
    const tabs = document.querySelectorAll('.tab');
    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const target = tab.dataset.tab;

            // Tab butonları
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            tab.classList.add('active');

            // Tab içerikleri
            document.querySelectorAll('.tab-content').forEach(tc => tc.classList.remove('active'));
            const content = document.getElementById(`tab-${target}`);
            if (content) content.classList.add('active');
        });
    });
}

// ─── File Count Update ──────────────────────────────────────────
function updateFileCount(count) {
    const badge = document.querySelector('.file-count');
    if (badge) badge.textContent = `${count} dosya`;
    const empty = document.getElementById('fileListEmpty');
    if (empty) empty.hidden = count > 0;
}

// ─── What-If Simülatörü ────────────────────────────────────────

function switchWhatifTab(scenario) {
    // Tab butonları
    document.querySelectorAll('.whatif-tab').forEach(t => t.classList.remove('active'));
    document.querySelector(`.whatif-tab[data-scenario="${scenario}"]`).classList.add('active');

    // Senaryo formları
    document.querySelectorAll('.whatif-scenario').forEach(s => s.classList.remove('active'));
    document.getElementById(`scenario-${scenario}`).classList.add('active');
}

function fillLogisticsPreset() {
    const select = document.getElementById('whatifLogisticsPreset');
    const textarea = document.getElementById('whatifLogistics');
    if (select.value) {
        textarea.value = select.value;
    }
}

async function runCurrencySimulation() {
    if (typeof PROCESS_ID === 'undefined') return;

    const currency = document.getElementById('whatifCurrency').value;
    const rate = parseFloat(document.getElementById('whatifRate').value);

    if (!rate || rate <= 0) {
        showToast('Geçerli bir kur değeri giriniz', 'error');
        return;
    }

    const resultDiv = document.getElementById('whatifResult');
    resultDiv.style.display = 'block';
    resultDiv.innerHTML = '<div class="whatif-spinner"><div class="spinner spinner-sm"></div><p>Senaryo simüle ediliyor...</p></div>';

    try {
        const response = await fetch(`/api/whatif/${PROCESS_ID}/currency`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                senaryo_currency: currency,
                senaryo_rate: rate,
            }),
        });

        const data = await readJson(response);
        if (!response.ok) {
            throw new Error(data.detail || 'Simülasyon hatası');
        }

        renderWhatifResult(data);
        showToast('Simülasyon tamamlandı!', 'success');

    } catch (error) {
        resultDiv.innerHTML = `<div class="whatif-spinner is-error">${icon('x-circle', 20)}<p>${escapeHtml(error.message)}</p></div>`;
        showToast(`Simülasyon hatası: ${error.message}`, 'error');
    }
}

async function runLogisticsSimulation() {
    if (typeof PROCESS_ID === 'undefined') return;

    const aciklama = document.getElementById('whatifLogistics').value.trim();

    if (!aciklama) {
        showToast('Lojistik senaryo açıklaması giriniz', 'error');
        return;
    }

    const resultDiv = document.getElementById('whatifResult');
    resultDiv.style.display = 'block';
    resultDiv.innerHTML = '<div class="whatif-spinner"><div class="spinner spinner-sm"></div><p>Senaryo simüle ediliyor...</p></div>';

    try {
        const response = await fetch(`/api/whatif/${PROCESS_ID}/logistics`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                senaryo_aciklama: aciklama,
            }),
        });

        const data = await readJson(response);
        if (!response.ok) {
            throw new Error(data.detail || 'Simülasyon hatası');
        }

        renderWhatifResult(data);
        showToast('Simülasyon tamamlandı!', 'success');

    } catch (error) {
        resultDiv.innerHTML = `<div class="whatif-spinner is-error">${icon('x-circle', 20)}<p>${escapeHtml(error.message)}</p></div>`;
        showToast(`Simülasyon hatası: ${error.message}`, 'error');
    }
}

function renderWhatifResult(data) {
    const resultDiv = document.getElementById('whatifResult');
    const e = escapeHtml;
    const fmt = (n) => Number(n).toLocaleString('tr-TR', { maximumFractionDigits: 2 });

    let html = `
        <div class="whatif-result-header">
            <h4>${icon('chart', 18)} Simülasyon sonuçları</h4>
        </div>
        <p style="color:var(--text-secondary); margin-bottom:16px; font-size:0.9rem;">
            ${e(data.senaryo_ozeti)}
        </p>
    `;

    // Etki Analizi Kartları
    if (Array.isArray(data.etki_analizi) && data.etki_analizi.length > 0) {
        for (const etki of data.etki_analizi) {
            const seviye = String(etki.etki_seviyesi || 'Orta').toLowerCase();
            let badgeClass = 'impact-mid';
            if (seviye === 'düşük' || seviye === 'low') badgeClass = 'impact-low';
            else if (seviye === 'yüksek' || seviye === 'high') badgeClass = 'impact-high';
            else if (seviye === 'kritik' || seviye === 'critical') badgeClass = 'impact-critical';

            const degisim = Number(etki.degisim_yuzde);
            const hasPrice = etki.mevcut_fiyat_try != null && !isNaN(Number(etki.mevcut_fiyat_try));

            html += `
                <div class="whatif-impact-card">
                    <div class="whatif-impact-header">
                        <h5>${icon('building', 16)} ${e(etki.firma_adi || 'Bilinmeyen')}</h5>
                        <span class="whatif-impact-badge ${badgeClass}">${e(etki.etki_seviyesi || 'Orta')}</span>
                    </div>
                    <div class="whatif-impact-details">
                        ${etki.aciklama ? `<p>${e(etki.aciklama)}</p>` : ''}
                        ${hasPrice ? `<p>${icon('coins', 14)} Mevcut: ${fmt(etki.mevcut_fiyat_try)} TRY → Senaryo: ${fmt(etki.senaryo_fiyat_try)} TRY${isNaN(degisim) ? '' : ` (${degisim > 0 ? '+' : ''}${fmt(degisim)}%)`}</p>` : ''}
                        ${etki.etkilenen_rota ? `<p>${icon('route', 14)} Etkilenen rota: ${e(etki.etkilenen_rota)}</p>` : ''}
                        ${etki.alternatif_rota ? `<p>${icon('arrow-right', 14)} Alternatif: ${e(etki.alternatif_rota)}</p>` : ''}
                        ${etki.ek_maliyet_tahmini ? `<p>${icon('receipt', 14)} Ek maliyet: ${e(etki.ek_maliyet_tahmini)}</p>` : ''}
                        ${etki.ek_sure_tahmini ? `<p>${icon('clock', 14)} Ek süre: ${e(etki.ek_sure_tahmini)}</p>` : ''}
                    </div>
                </div>
            `;
        }
    }

    // Yeni Sıralama
    if (Array.isArray(data.yeni_siralama) && data.yeni_siralama.length > 0) {
        html += `
            <div class="whatif-ranking">
                <h4>${icon('list', 16)} Senaryo sonrası sıralama</h4>
                <ol>
                    ${data.yeni_siralama.map(f => `<li>${e(f)}</li>`).join('')}
                </ol>
            </div>
        `;
    }

    // Tavsiye
    if (data.tavsiye) {
        html += `
            <div class="whatif-advice">
                ${icon('lightbulb', 18)}<div><strong>Tavsiye</strong><p>${e(data.tavsiye)}</p></div>
            </div>
        `;
    }

    // Risk Uyarıları
    if (Array.isArray(data.risk_uyarilari) && data.risk_uyarilari.length > 0) {
        html += `
            <ul class="whatif-warnings">
                ${data.risk_uyarilari.map(u => `<li>${icon('alert', 14)}<span>${e(u)}</span></li>`).join('')}
            </ul>
        `;
    }

    resultDiv.innerHTML = html;
}
