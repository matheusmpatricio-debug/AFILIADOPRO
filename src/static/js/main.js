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
            count.textContent = data.notificacoes.length;
        }
    } catch (e) {
        // silencioso
    }
}
atualizarNotificacoes();
setInterval(atualizarNotificacoes, 10000);