/**
 * ProcureVision — Frontend JS
 * Drag & drop dosya yükleme, AI analiz tetikleme, dinamik güncelleme
 */

// ─── Toast Notification ─────────────────────────────────────────
function showToast(message, type = 'info') {
    let container = document.querySelector('.toast-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'toast-container';
        document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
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

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || 'Yükleme hatası');
        }

        // Yüklenen dosyaları listeye ekle
        if (data.uploaded && data.uploaded.length > 0) {
            const fileList = document.getElementById('fileList');
            for (const f of data.uploaded) {
                const ext = f.filename.split('.').pop().toLowerCase();
                let icon = '📄';
                if (ext === 'xlsx' || ext === 'xls') icon = '📊';
                else if (ext === 'docx' || ext === 'doc') icon = '📝';

                const item = document.createElement('div');
                item.className = 'file-item';
                item.dataset.fileId = f.id;
                item.innerHTML = `
                    <div class="file-icon">${icon}</div>
                    <div class="file-info">
                        <span class="file-name">${f.filename}</span>
                        <span class="file-size">${f.char_count} karakter</span>
                    </div>
                    <button class="btn-icon" onclick="deleteFile('${PROCESS_ID}', '${f.id}', this)" title="Sil">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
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
            throw new Error('Silme hatası');
        }

        // DOM'dan kaldır
        const item = btn.closest('.file-item');
        if (item) {
            item.style.opacity = '0';
            item.style.transform = 'translateX(-20px)';
            setTimeout(() => item.remove(), 200);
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
    analyzeBtnText.textContent = '⏳ Analiz Ediliyor...';

    // Sonuç panelini güncelle
    resultsContent.innerHTML = `
        <div class="analyzing-state">
            <div class="spinner"></div>
            <h3>AI Analiz Ediliyor...</h3>
            <p>Bu işlem dosya sayısına göre 30 saniye ile birkaç dakika arasında sürebilir.</p>
            <div class="progress-steps" id="progressSteps">
                <div class="step active">📄 Dosyalar okunuyor...</div>
                <div class="step">🤖 Veriler çıkarılıyor...</div>
                <div class="step">🌍 İstihbarat toplanıyor...</div>
                <div class="step">📊 Karşılaştırma yapılıyor...</div>
                <div class="step">✅ Tamamlandı</div>
            </div>
        </div>
    `;

    // Simüle progress
    simulateProgress();

    try {
        const response = await fetch(`/api/analyze/${processId}`, {
            method: 'POST',
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || 'Analiz hatası');
        }

        showToast('Analiz tamamlandı!', 'success');

        // Sayfayı yenile (sonuçları göster)
        window.location.reload();

    } catch (error) {
        showToast(`Analiz hatası: ${error.message}`, 'error');
        analyzeBtn.disabled = false;
        analyzeBtnText.textContent = '🤖 AI Analiz Et';

        resultsContent.innerHTML = `
            <div class="empty-results">
                <h3>❌ Analiz başarısız</h3>
                <p>${error.message}</p>
                <p style="margin-top:12px; font-size:0.8rem; color:var(--text-muted)">
                    API key'inizi kontrol edin ve tekrar deneyin.
                </p>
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
            throw new Error('Silme hatası');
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
    resultDiv.innerHTML = '<div class="whatif-spinner"><div class="spinner" style="width:32px;height:32px;margin:0 auto"></div><p>🔮 Senaryo simüle ediliyor...</p></div>';

    try {
        const response = await fetch(`/api/whatif/${PROCESS_ID}/currency`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                senaryo_currency: currency,
                senaryo_rate: rate,
            }),
        });

        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || 'Simülasyon hatası');
        }

        const data = await response.json();
        renderWhatifResult(data);
        showToast('Simülasyon tamamlandı!', 'success');

    } catch (error) {
        resultDiv.innerHTML = `<div class="whatif-spinner"><p>❌ ${error.message}</p></div>`;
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
    resultDiv.innerHTML = '<div class="whatif-spinner"><div class="spinner" style="width:32px;height:32px;margin:0 auto"></div><p>🔮 Senaryo simüle ediliyor...</p></div>';

    try {
        const response = await fetch(`/api/whatif/${PROCESS_ID}/logistics`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                senaryo_aciklama: aciklama,
            }),
        });

        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || 'Simülasyon hatası');
        }

        const data = await response.json();
        renderWhatifResult(data);
        showToast('Simülasyon tamamlandı!', 'success');

    } catch (error) {
        resultDiv.innerHTML = `<div class="whatif-spinner"><p>❌ ${error.message}</p></div>`;
        showToast(`Simülasyon hatası: ${error.message}`, 'error');
    }
}

function renderWhatifResult(data) {
    const resultDiv = document.getElementById('whatifResult');

    let html = `
        <div class="whatif-result-header">
            <h4>📊 Simülasyon Sonuçları</h4>
        </div>
        <p style="color:var(--text-secondary); margin-bottom:16px; font-size:0.9rem;">
            ${data.senaryo_ozeti || ''}
        </p>
    `;

    // Etki Analizi Kartları
    if (data.etki_analizi && data.etki_analizi.length > 0) {
        for (const etki of data.etki_analizi) {
            const seviye = (etki.etki_seviyesi || 'Orta').toLowerCase();
            let badgeClass = 'impact-mid';
            if (seviye === 'düşük' || seviye === 'low') badgeClass = 'impact-low';
            else if (seviye === 'yüksek' || seviye === 'high') badgeClass = 'impact-high';
            else if (seviye === 'kritik' || seviye === 'critical') badgeClass = 'impact-critical';

            html += `
                <div class="whatif-impact-card">
                    <div class="whatif-impact-header">
                        <h5>🏢 ${etki.firma_adi || 'Bilinmeyen'}</h5>
                        <span class="whatif-impact-badge ${badgeClass}">${etki.etki_seviyesi || 'Orta'}</span>
                    </div>
                    <div class="whatif-impact-details">
                        ${etki.aciklama ? `<p>${etki.aciklama}</p>` : ''}
                        ${etki.mevcut_fiyat_try ? `<p>💰 Mevcut: ${Number(etki.mevcut_fiyat_try).toLocaleString('tr-TR')} TRY → Senaryo: ${Number(etki.senaryo_fiyat_try).toLocaleString('tr-TR')} TRY (${etki.degisim_yuzde > 0 ? '+' : ''}${etki.degisim_yuzde}%)</p>` : ''}
                        ${etki.etkilenen_rota ? `<p>🚛 Etkilenen Rota: ${etki.etkilenen_rota}</p>` : ''}
                        ${etki.alternatif_rota ? `<p>🔄 Alternatif: ${etki.alternatif_rota}</p>` : ''}
                        ${etki.ek_maliyet_tahmini ? `<p>💸 Ek Maliyet: ${etki.ek_maliyet_tahmini}</p>` : ''}
                        ${etki.ek_sure_tahmini ? `<p>⏱️ Ek Süre: ${etki.ek_sure_tahmini}</p>` : ''}
                    </div>
                </div>
            `;
        }
    }

    // Yeni Sıralama
    if (data.yeni_siralama && data.yeni_siralama.length > 0) {
        html += `
            <div class="whatif-ranking">
                <h4>🏆 Senaryo Sonrası Sıralama</h4>
                <ol>
                    ${data.yeni_siralama.map(f => `<li>${f}</li>`).join('')}
                </ol>
            </div>
        `;
    }

    // Tavsiye
    if (data.tavsiye) {
        html += `
            <div class="whatif-advice">
                <strong>💡 Tavsiye:</strong> ${data.tavsiye}
            </div>
        `;
    }

    // Risk Uyarıları
    if (data.risk_uyarilari && data.risk_uyarilari.length > 0) {
        html += `
            <ul class="whatif-warnings">
                ${data.risk_uyarilari.map(u => `<li>⚠️ ${u}</li>`).join('')}
            </ul>
        `;
    }

    resultDiv.innerHTML = html;
}
