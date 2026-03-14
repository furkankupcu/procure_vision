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

    // Tıklama ile dosya seç
    uploadZone.addEventListener('click', () => fileInput.click());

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
    const originalHTML = uploadZone.innerHTML;
    uploadZone.innerHTML = '<div class="spinner" style="width:32px;height:32px;margin:0 auto"></div><p class="upload-text">Yükleniyor...</p>';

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
        uploadZone.innerHTML = originalHTML;
        // Re-attach click event
        uploadZone.addEventListener('click', () => document.getElementById('fileInput').click());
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
