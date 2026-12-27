// JS global - AfiliadoPro

// Simular salvamento de formulários na página de configurações
document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('form').forEach(form => {
        form.addEventListener('submit', e => {
            e.preventDefault();
            const formData = new FormData(form);
            const data = Object.fromEntries(formData);
            // Enviar para backend (stub: apenas confirmação)
            fetch(form.dataset.target || '/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            }).then(r => r.json()).then(data => {
                if (data.success) {
                    alert('Salvo com sucesso!');
                } else {
                    alert('Erro: ' + (data.erro || 'desconhecido'));
                }
            }).catch(() => {
                alert('Não foi possível salvar (servidor fora). Use apenas em modo demonstração.');
            });
        });
    });
});

// Atualizar contador de notificações
async function atualizarNotificacoes() {
    try {
        const r = await fetch('/api/notificacoes');
        const data = await r.json();
        if (data.success) {
            const count = document.getElementById('sininho-count');
            if (count) count.textContent = data.notificacoes.length;
        }
    } catch (e) {
        // silencioso
    }
}
atualizarNotificacoes();
setInterval(atualizarNotificacoes, 10000);

// Fecha o popup de notificações
function closeNotifications() {
    const popup = document.getElementById('notifications-popup');
    if (popup) popup.classList.remove('open');
}

// Abre/fechamento do popup de notificações
function setupNotificationsPopup() {
    const bell = document.getElementById('notification-bell');
    const popup = document.getElementById('notifications-popup');
    if (!bell || !popup) return;
    bell.addEventListener('click', function(e) {
        e.stopPropagation();
        popup.classList.toggle('open');
    });
    document.addEventListener('click', function(e) {
        if (!e.target.closest('#notification-bell') && !e.target.closest('.notifications-popup')) {
            popup.classList.remove('open');
        }
    });
}

// Botão de sair: confirma e chama o endpoint de encerramento
function setupExitButton() {
    const modal = document.getElementById('exit-modal');
    const confirmBtn = document.getElementById('confirm-exit');
    if (!modal || !confirmBtn) return;

    const exitBtn = document.getElementById('exit-btn');
    if (exitBtn) {
        exitBtn.addEventListener('click', function() {
            modal.classList.add('active');
        });
    }

    confirmBtn.addEventListener('click', async function() {
        confirmBtn.textContent = 'Encerrando...';
        confirmBtn.disabled = true;
        try {
            await fetch('/api/encerrar', { method: 'POST' });
            // O servidor encerra; nada mais a fazer
        } catch (e) {
            console.log('Encerramento solicitado');
        }
    });

    const cancelBtn = modal.querySelector('.modal-footer .btn-secondary');
    if (cancelBtn) {
        cancelBtn.addEventListener('click', function() {
            modal.classList.remove('active');
        });
    }
}

// Atualizar contador da fila
async function atualizarFila() {
    try {
        const r = await fetch('/api/fila');
        const data = await r.json();
        const count = document.getElementById('queue-count');
        if (count) count.textContent = (data.pending !== undefined ? data.pending : data) || 0;
    } catch (e) {
        // silencioso
    }
}
atualizarFila();
setInterval(atualizarFila, 30000);

// Setup global
document.addEventListener('DOMContentLoaded', function() {
    setupNotificationsPopup();
    setupExitButton();
    const pauseBtn = document.getElementById('pause-btn');
    if (pauseBtn) {
        pauseBtn.addEventListener('click', function() {
            const status = document.getElementById('status-indicator');
            if (status) {
                status.classList.toggle('paused');
            }
            pauseBtn.textContent = '⏸️';
            pauseBtn.setAttribute('aria-pressed', 'false');
        });
    }
});
