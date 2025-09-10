import heapq
from gerador import LinearCongruentialGenerator

# ======================
# CONFIGURAÇÃO DO CASO
# ======================
count = 100000
t_primeira_chegada = 1.5
seed = 42

# Fila 1: G/G/2/3, chegadas 1..4, atendimento 3..4
fila1_cfg = {
    "nome": "F1",
    "chegada_intervalo": (1, 4),
    "servico_intervalo": (3, 4),
    "servidores": 2,
    "capacidade": 3
}

# Fila 2: G/G/1/5, sem chegadas externas, atendimento 2..3
fila2_cfg = {
    "nome": "F2",
    "chegada_intervalo": None,
    "servico_intervalo": (2, 3),
    "servidores": 1,
    "capacidade": 5
}

# Roteamento: F1 -> F2 -> OUT
roteamento = {
    "F1": {"F2": 1.0},
    "F2": {"OUT": 1.0}
}

# ======================
# INFRAESTRUTURA
# ======================

fila_eventos = []
gerador = LinearCongruentialGenerator(seed=seed)


class Evento:
    def __init__(self, tempo, tipo, fila=None):
        self.tempo = tempo
        self.tipo = tipo  # "chegada" ou "saida"
        self.fila = fila  # "F1", "F2", etc.

    def __lt__(self, other):
        return self.tempo < other.tempo


def NextEvent():
    return heapq.heappop(fila_eventos)


def push_event(evento):
    heapq.heappush(fila_eventos, evento)


def U(A, B):
    """Uniforme em [A,B] usando o gerador LCG. Cada chamada consome um aleatório."""
    p = gerador.NextRandom()
    global count
    count -= 1
    return A + ((B - A) * p)


def sample_prob(p):
    """Retorna True com probabilidade p (consome 1 aleatório)."""
    global count
    r = gerador.NextRandom()
    count -= 1
    return r < p


def atualiza_tempos(fila_obj, t_novo):
    """Atualiza o acumulador de tempo-estado da fila passada até t_novo."""
    tempo_decorrido = t_novo - fila_obj.ultimo_t[0]
    if tempo_decorrido < 0:
        raise ValueError("Tempo decorrido negativo")
    n_atual = fila_obj.n
    if n_atual > fila_obj.k:
        fila_obj.tempo_estado[fila_obj.k] += tempo_decorrido
    else:
        fila_obj.tempo_estado[n_atual] += tempo_decorrido
    fila_obj.ultimo_t[0] = t_novo


class Fila:
    def __init__(self, nome, servidores, capacidade, intervalo_servico, intervalo_chegada=None):
        self.nome = nome
        self.c = servidores
        self.k = capacidade
        # intervalo de serviço (aS, bS)
        self.aS, self.bS = intervalo_servico
        # intervalo de chegada (aC, bC) ou None
        self.chegada_intervalo = intervalo_chegada

        # estado dinâmico
        self.n = 0         # clientes no sistema (em atendimento + na fila)
        self.busy = 0      # servidores ocupados
        self.fila = 0      # clientes esperando na fila (não em serviço)
        self.perdas = 0
        self.atendidos = 0

        # estatísticas de tempo por estado (0..k)
        self.tempo_estado = [0.0] * (capacidade + 1)
        self.ultimo_t = [0.0]


# ======================
# SIMULADOR
# ======================

def simulador():
    global count, fila_eventos, gerador

    # zera fila de eventos (para reruns)
    fila_eventos = []

    # (re)cria filas
    F1 = Fila(fila1_cfg["nome"], fila1_cfg["servidores"], fila1_cfg["capacidade"],
              fila1_cfg["servico_intervalo"], fila1_cfg["chegada_intervalo"])
    F2 = Fila(fila2_cfg["nome"], fila2_cfg["servidores"], fila2_cfg["capacidade"],
              fila2_cfg["servico_intervalo"], fila2_cfg["chegada_intervalo"])
    filas = {"F1": F1, "F2": F2}

    # agenda primeira chegada (somente em F1 neste caso)
    push_event(Evento(t_primeira_chegada, "chegada", "F1"))

    tempo_global = 0.0

    while count > 0 and fila_eventos:
        evento = NextEvent()
        t = evento.tempo
        tempo_global = t

        # Atualizar tempos de todas as filas (importantíssimo para redes)
        for f in filas.values():
            atualiza_tempos(f, t)

        fila_nome = evento.fila
        fila = filas[fila_nome]

        if evento.tipo == "chegada":
            # agenda próxima chegada desta fila (se ela tiver chegadas externas)
            if fila.chegada_intervalo is not None:
                aC, bC = fila.chegada_intervalo
                if count > 0:
                    push_event(Evento(t + U(aC, bC), "chegada", fila_nome))

            # tratar a entrada do cliente na fila
            if fila.n < fila.k:
                fila.n += 1
                if fila.busy < fila.c:
                    fila.busy += 1
                    push_event(Evento(t + U(fila.aS, fila.bS), "saida", fila_nome))
                else:
                    fila.fila += 1
            else:
                fila.perdas += 1

        elif evento.tipo == "saida":
            fila.atendidos += 1
            fila.n -= 1

            # Roteamento: decide para qual fila enviar (ou OUT)
            destinos = roteamento.get(fila_nome, {})
            for destino, prob in destinos.items():
                if destino == "OUT":
                    continue
                # se prob == 1.0, roteia determinístico; senão amostra
                vai = (prob >= 1.0) or sample_prob(prob)
                if vai:
                    prox = filas[destino]
                    if prox.n < prox.k:
                        prox.n += 1
                        if prox.busy < prox.c:
                            prox.busy += 1
                            push_event(Evento(t + U(prox.aS, prox.bS), "saida", prox.nome))
                        else:
                            prox.fila += 1
                    else:
                        prox.perdas += 1

            # libera servidor da fila atual e, se houver fila de espera,
            # inicia atendimento do próximo
            if fila.fila > 0:
                fila.fila -= 1
                push_event(Evento(t + U(fila.aS, fila.bS), "saida", fila_nome))
            else:
                fila.busy -= 1

    return {"filas": filas, "tempo_global": tempo_global}


# ======================
# MAIN (saída)
# ======================

def main():
    res = simulador()

    print("\n=== Resultados da Simulação Tandem ===")
    print(f"Tempo global: {res['tempo_global']:.4f}\n")

    for nome in ["F1", "F2"]:
        fila = res["filas"][nome]
        tt = sum(fila.tempo_estado)
        if tt == 0:
            tt = 1.0  # evita divisão por zero (caso extremo)
        print(f"Fila {nome} (G/G/{fila.c}/{fila.k})")
        for i, t in enumerate(fila.tempo_estado):
            print(f"  Estado {i}: {t:.4f} ({100 * t / tt:.2f}%)")
        print(f"  Atendidos: {fila.atendidos} | Perdas: {fila.perdas}\n")


if __name__ == "__main__":
    main()
