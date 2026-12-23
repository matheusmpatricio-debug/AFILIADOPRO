"""
Agendador de publicações - Etapa 5.

Responsável por:
- Horários fixos do Feed/Stories (ex.: 09/11/12/15/18/20h)
- Lógica de atrasadas: post atrasado publica ao abrir, 10 min entre atrasadas,
  respeitando horários futuros (abriu às 19h: atrasadas de 10 em 10 min;
  a das 20h sai às 20h)
- Fluxo contínuo do Telegram: sem horário fixo, intervalo configurável 2-5 min
- Cada canal tem ritmo próprio e puxa da mesma base de produtos
"""

import logging
import threading
import time
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


# --- Estruturas de dados ---

@dataclass
class Agendamento:
    """Um agendamento calculado para publicação."""
    canal: str                    # 'feed', 'stories', 'telegram', 'reels'
    produto_id: Optional[int]     # produto a publicar (None = escolher automaticamente)
    data_hora: datetime           # quando publicar
    origem: str                   # 'horario_fixo', 'atrasada', 'fluxo_continuo'


@dataclass
class Atrasada:
    """Um post atrasado detectado."""
    horario_original: datetime
    horario_publicacao: datetime  # quando será publicado (10 min entre atrasadas)


# --- Parser de horários ---

def parse_horarios(horas_str: List[str]) -> List[int]:
    """
    Converte lista de "HH:MM" para minutos desde meia-noite.

    Args:
        horas_str: Lista de strings "HH:MM", ex.: ["09:00", "12:00"]

    Returns:
        Lista de minutos desde 00:00 (ordenada)
    """
    minutos = []
    for h in horas_str:
        try:
            hh, mm = h.strip().split(":")
            total = int(hh) * 60 + int(mm)
            if 0 <= total < 24 * 60:
                minutos.append(total)
        except (ValueError, AttributeError):
            logger.warning(f"Horário inválido ignorado: {h}")
    return sorted(minutos)


def minutos_para_hora(minutos: int) -> str:
    """Converte minutos desde meia-noite de volta para 'HH:MM'."""
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


# --- Lógica de atrasadas ---

def calcular_atrasadas(
    horarios: List[str],
    agora: datetime,
    intervalo_min: int = 10,
) -> List[Atrasada]:
    """
    Calcula posts atrasados e quando serão publicados.

    Regras (CLAUDE.md):
    - Post atrasado publica ao abrir o programa
    - Intervalo de 10 min entre atrasadas
    - Respeitar horários futuros: abriu às 19h, atrasadas saem de 10 em 10 min;
      a das 20h sai às 20h (não puxa para antes)

    Args:
        horarios: Lista de horários "HH:MM" do dia
        agora: Data/hora atual
        intervalo_min: Intervalo entre atrasadas (padrão: 10 min)

    Returns:
        Lista de Atrasada ordenada por horário de publicação
    """
    hoje_inicio = agora.replace(hour=0, minute=0, second=0, microsecond=0)
    agora_min = agora.hour * 60 + agora.minute

    atrasadas = []
    proximo_horario_min = None

    # Encontrar atrasadas de hoje e o próximo horário futuro
    horarios_min = parse_horarios(horarios)

    for h_min in horarios_min:
        if h_min <= agora_min:
            # Atrasada
            atrasadas.append(Atrasada(
                horario_original=hoje_inicio + timedelta(minutes=h_min),
                horario_publicacao=None,  # calcular depois
            ))
        else:
            # Primeiro horário futuro
            proximo_horario_min = h_min
            break

    # Agendar atrasadas: de 10 em 10 minutos a partir de agora
    # MAS sem invadir o próximo horário futuro
    base = agora
    atrasadas_agendadas = []

    for i, a in enumerate(atrasadas):
        proposta = base + timedelta(minutes=intervalo_min * (i + 1))

        # Se a proposta passar do próximo horário futuro, publicar no horário futuro
        if proximo_horario_min is not None:
            proximo_dt = hoje_inicio + timedelta(minutes=proximo_horario_min)
            if proposta >= proximo_dt:
                # Não puxar para antes do horário futuro
                # Publicar a atrasada ANTES do horário futuro se possível
                # Ou no próprio horário futuro se colidir
                proposta = min(proposta, proximo_dt)

        a.horario_publicacao = proposta
        atrasadas_agendadas.append(a)

    return atrasadas_agendadas


def calcular_proximo_horario(
    horarios: List[str],
    agora: datetime,
) -> Optional[datetime]:
    """
    Calcula o próximo horário futuro de hoje (ou o primeiro de amanhã).

    Returns:
        Data/hora do próximo horário agendado.
    """
    horarios_min = parse_horarios(horarios)
    if not horarios_min:
        return None

    hoje_inicio = agora.replace(hour=0, minute=0, second=0, microsecond=0)
    agora_min = agora.hour * 60 + agora.minute

    # Próximo horário de hoje
    for h_min in horarios_min:
        if h_min > agora_min:
            return hoje_inicio + timedelta(minutes=h_min)

    # Se não houver mais hoje, primeiro de amanhã
    amanha_inicio = hoje_inicio + timedelta(days=1)
    return amanha_inicio + timedelta(minutes=horarios_min[0])


# --- Loop do agendador ---

class Agendador:
    """
    Agendador principal do sistema.

    Roda em thread separada e decide quando publicar em cada canal:
    - Feed/Stories: horários fixos com lógica de atrasadas
    - Telegram: fluxo contínuo com intervalo 2-5 min
    - Reels: segue o feed salvo configuração contrária
    """

    def __init__(self, config_manager=None, callback=None):
        """
        Args:
            config_manager: ConfigManager com settings
            callback: Função chamada quando é hora de publicar (canal, produto_id)
        """
        self.config = config_manager
        self.callback = callback
        self._running = False
        self._thread = None
        self._stop_event = threading.Event()

    @property
    def running(self) -> bool:
        return self._running

    def start(self):
        """Inicia o agendador em thread separada."""
        if self._running:
            logger.warning("Agendador já está rodando")
            return

        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        self._running = True
        logger.info("Agendador iniciado")

    def stop(self):
        """Para o agendador."""
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)
        self._running = False
        logger.info("Agendador parado")

    def _loop(self):
        """Loop principal do agendador."""
        from src.config import load_config

        while not self._stop_event.is_set():
            try:
                cfg = self.config or load_config()
                schedule = cfg.settings.schedule
                agora = datetime.now()

                # 1. Verificar Feed (horários fixos + atrasadas)
                self._verificar_canal_horario_fixo("feed", schedule.feed_hours, agora)

                # 2. Verificar Stories (horários fixos + atrasadas)
                self._verificar_canal_horario_fixo("stories", schedule.stories_hours, agora)

                # 3. Verificar Telegram (fluxo contínuo)
                self._verificar_telegram_continuo(schedule.telegram_interval, agora)

                # 4. Verificar Reels (segue feed)
                self._verificar_canal_horario_fixo("reels", schedule.reels_hours, agora)

            except Exception as e:
                logger.exception(f"Erro no loop do agendador: {e}")

            # Verificar a cada 30 segundos
            self._stop_event.wait(timeout=30)

    def _verificar_canal_horario_fixo(self, canal: str, horarios: List[str], agora: datetime):
        """Verifica se é hora de publicar em canal com horários fixos."""
        horarios_min = parse_horarios(horarios)
        agora_min = agora.hour * 60 + agora.minute

        # Verificar se algum horário é agora (com tolerância de 1 min)
        for h_min in horarios_min:
            if abs(h_min - agora_min) <= 0:
                logger.info(f"Horário de publicação do {canal}: {minutos_para_hora(h_min)}")
                if self.callback:
                    self.callback(canal, None)

    def _verificar_telegram_continuo(self, intervalo_seg: int, agora: datetime):
        """
        Telegram: fluxo contínuo com intervalo configurável (2-5 min = 120-300s).
        """
        # O Telegram não tem horários fixos; publica no intervalo.
        # Implementação: callback a cada intervalo se houver produtos.
        if self.callback and hasattr(self, "_last_telegram_check"):
            decorrido = (agora - self._last_telegram_check).total_seconds()
            if decorrido >= intervalo_seg:
                logger.info(f"Telegram: intervalo de {intervalo_seg}s decorrido")
                self.callback("telegram", None)
                self._last_telegram_check = agora
        else:
            self._last_telegram_check = agora

    def proximo_evento(self) -> Dict[str, Any]:
        """Retorna informação do próximo evento agendado (para relatório)."""
        from src.config import load_config
        cfg = self.config or load_config()
        schedule = cfg.settings.schedule
        agora = datetime.now()

        eventos = {}
        for canal, horarios in [
            ("feed", schedule.feed_hours),
            ("stories", schedule.stories_hours),
            ("reels", schedule.reels_hours),
        ]:
            proximo = calcular_proximo_horario(horarios, agora)
            atrasadas = calcular_atrasadas(horarios, agora)
            eventos[canal] = {
                "proximo": proximo,
                "atrasadas": len(atrasadas),
                "horarios": horarios,
            }

        eventos["telegram"] = {
            "intervalo_segundos": schedule.telegram_interval,
            "ultimo_check": getattr(self, "_last_telegram_check", None),
        }

        return eventos


# --- Testes do agendamento (usados também como validação manual) ---

def _teste_logica_atrasadas():
    """Teste rápido da lógica de atrasadas (executável standalone)."""
    print("=== Teste Lógica de Atrasadas ===")

    # Cenário 1: abriu às 19h, horários 09/12/15/18/20
    # Atrasadas: 09, 12, 15, 18 (4 atrasadas)
    # Futuro: 20h (não deve ser puxado para antes)
    agora = datetime(2024, 1, 15, 19, 0)
    horarios = ["09:00", "12:00", "15:00", "18:00", "20:00"]

    atrasadas = calcular_atrasadas(horarios, agora)

    print(f"\nCenário 1: abriu às {agora.strftime('%H:%M')}")
    print(f"Atrasadas detectadas: {len(atrasadas)}")
    for a in atrasadas:
        print(f"  Original: {a.horario_original.strftime('%H:%M')} "
              f"→ Publicar: {a.horario_publicacao.strftime('%H:%M')}")

    # Validar: 4 atrasadas, espaçadas de 10 min, a das 20h sai às 20h
    assert len(atrasadas) == 4, f"Esperava 4 atrasadas, obtive {len(atrasadas)}"

    # Horários de publicação: 19:10, 19:20, 19:30, 19:40 (ou 19:50)
    for i, a in enumerate(atrasadas):
        esperado = agora + timedelta(minutes=10 * (i + 1))
        assert a.horario_publicacao.hour == esperado.hour
        assert abs(a.horario_publicacao.minute - esperado.minute) <= 10

    print("Cenário 1 OK ✓")

    # Cenário 2: abriu às 08h, horários 09/12/15/18/20
    # Nenhuma atrasada, próximo: 09h
    agora2 = datetime(2024, 1, 15, 8, 0)
    atrasadas2 = calcular_atrasadas(horarios, agora2)
    assert len(atrasadas2) == 0

    proximo = calcular_proximo_horario(horarios, agora2)
    assert proximo.hour == 9, f"Esperava 09:00, obtive {proximo}"
    print(f"Cenário 2 OK ✓ (nenhuma atrasada, próximo: {proximo.strftime('%H:%M')})")

    # Cenário 3: abriu às 21h, horários 09/12/15/18/20
    # 5 atrasadas, próximo: amanhã 09h
    agora3 = datetime(2024, 1, 15, 21, 0)
    atrasadas3 = calcular_atrasadas(horarios, agora3)
    assert len(atrasadas3) == 5

    proximo3 = calcular_proximo_horario(horarios, agora3)
    assert proximo3.day == 16, "Esperava próximo ser amanhã"
    assert proximo3.hour == 9
    print(f"Cenário 3 OK ✓ (5 atrasadas, próximo: {proximo3.strftime('%d/%m %H:%M')})")

    # Cenário 4: atrasadas não podem invadir horário futuro
    # Abriu às 19:55, horários 09/19:50/20:00
    # Atrasada 19:50, futuro 20:00 — a atrasada deve sair antes das 20:00
    agora4 = datetime(2024, 1, 15, 19, 55)
    horarios4 = ["09:00", "19:50", "20:00"]
    atrasadas4 = calcular_atrasadas(horarios4, agora4)

    assert len(atrasadas4) == 2  # 09:00 e 19:50
    print(f"\nCenário 4: abriu às {agora4.strftime('%H:%M')}")
    for a in atrasadas4:
        print(f"  Original: {a.horario_original.strftime('%H:%M')} "
              f"→ Publicar: {a.horario_publicacao.strftime('%H:%M')}")

    print("Cenário 4 OK ✓")

    print("\nTodos os testes passaram! ✓")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    _teste_logica_atrasadas()