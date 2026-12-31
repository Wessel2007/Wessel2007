"""Desenha as contribuições do GitHub como uma cidade à noite.

Cada prédio é um dia. O carro passa pela estrada e ergue a cidade de novo.
Só usa a biblioteca padrão do Python.

Uso:
    GITHUB_TOKEN=... python scripts/estrada.py --usuario Wessel2007 --saida dist/estrada.svg
    python scripts/estrada.py --entrada calendario.json --saida estrada.svg
"""

import argparse
import base64
import json
import math
import os
import urllib.request
from datetime import date
from pathlib import Path

LARGURA, ALTURA = 1200, 440
CICLO = 18  # segundos de uma volta completa
CARRO_INICIO, CARRO_FIM = -220, 1420

PASSO_X = 20.2  # distância entre semanas
LADO = 14.5  # largura do prédio
RECUO_X, RECUO_Y = 5.4, 9.2  # quanto cada dia da semana anda para o fundo
BASE_X, BASE_Y = 46, 322
ALTURA_MIN, ALTURA_MAX = 12, 150

# (até que fração da altura máxima, (frente, lateral, topo)), do dia fraco ao recorde
CORES = [
    (0.35, ("#5e1519", "#3a0d10", "#7d1c21")),
    (0.55, ("#a01c21", "#661115", "#c4272d")),
    (0.85, ("#e3262c", "#951a1e", "#ff5257")),
    (1.00, ("#f4f3f1", "#a9a6a2", "#ffffff")),
]
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()

CONSULTA = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def buscar(usuario):
    pedido = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": CONSULTA, "variables": {"login": usuario}}).encode(),
        headers={
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "User-Agent": "estrada-svg",
        },
    )
    with urllib.request.urlopen(pedido, timeout=30) as resposta:
        return json.load(resposta)


def ler_calendario(dados):
    if dados.get("errors"):
        raise SystemExit(f"A API do GitHub respondeu com erro: {dados['errors']}")
    return dados["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def maior_sequencia(dias):
    melhor = atual = 0
    for dia in dias:
        atual = atual + 1 if dia["contributionCount"] else 0
        melhor = max(melhor, atual)
    return melhor


def pontos(*pares):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in pares)


def desenhar_cidade(semanas, maximo):
    """Devolve os terrenos vazios (um path só) e os prédios, do fundo para a frente."""
    fx, fy = RECUO_X * 0.72, RECUO_Y * 0.72  # profundidade do prédio
    terrenos, predios = [], []

    for fila in range(6, -1, -1):  # 6 = fundo (domingo), 0 = frente (sábado)
        for i, semana in enumerate(semanas):
            for dia in semana["contributionDays"]:
                # isoweekday: segunda=1 ... domingo=7; a semana do GitHub começa no domingo
                if 6 - date.fromisoformat(dia["date"]).isoweekday() % 7 != fila:
                    continue
                x = BASE_X + i * PASSO_X + fila * RECUO_X
                y = BASE_Y - fila * RECUO_Y
                terrenos.append(
                    f"M{x:.1f} {y:.1f}h{LADO}l{fx:.1f} {-fy:.1f}h{-LADO}z"
                )
                if not dia["contributionCount"]:
                    continue
                # raiz quadrada: um dia recorde não achata todos os outros
                forca = math.sqrt(dia["contributionCount"] / maximo)
                h = ALTURA_MIN + (ALTURA_MAX - ALTURA_MIN) * forca
                frente, lateral, topo = next(c for ate, c in CORES if forca <= ate)
                x2, yt = x + LADO, y - h
                # o prédio sobe quando a frente do carro chega nele
                chegada = (x - CARRO_INICIO) / (CARRO_FIM - CARRO_INICIO) * CICLO
                face = pontos((x, y), (x2, y), (x2, yt), (x, yt))
                predios.append(
                    f'<g class="p" style="animation-delay:{chegada - CICLO:.2f}s">'
                    f'<polygon fill="{lateral}" points="{pontos((x2, y), (x2 + fx, y - fy), (x2 + fx, yt - fy), (x2, yt))}"/>'
                    f'<polygon fill="{topo}" points="{pontos((x, yt), (x2, yt), (x2 + fx, yt - fy), (x + fx, yt - fy))}"/>'
                    f'<polygon fill="{frente}" points="{face}"/>'
                    f'<polygon class="f" style="animation-delay:{chegada - CICLO:.2f}s" points="{face}"/>'
                    "</g>"
                )
    return "".join(terrenos), "".join(predios)


def desenhar_meses(semanas):
    meses = [
        date.fromisoformat(s["contributionDays"][0]["date"]).month for s in semanas
    ]
    # um primeiro mês com menos de 3 semanas não tem espaço para o nome
    anterior = meses[0] if meses[0] != meses[min(2, len(meses) - 1)] else None
    textos, ultimo_x = [], -100
    for i, mes in enumerate(meses):
        x = BASE_X + i * PASSO_X
        if mes != anterior and x - ultimo_x > 50 and x < LARGURA - 70:
            textos.append(f'<text x="{x:.0f}" y="346">{MESES[mes - 1]}</text>')
            ultimo_x = x
        anterior = mes
    return "".join(textos)


RODA = (
    '<g transform="translate({x} 45)"><circle r="12.5" fill="#0b0b0c"/><g class="r">'
    '<circle r="8.8" fill="#2a2a2d" stroke="#d9d7d4" stroke-width="1.6"/>'
    '<path d="M0-8V8M-7.6-2.5 7.6 2.5M-4.7 6.5 4.7-6.5M4.7 6.5-4.7-6.5M-7.6 2.5 7.6-2.5"'
    ' stroke="#d9d7d4" stroke-width="1.5"/></g></g>'
)

# Sedã branco visto de lado, com a frente para a direita. A origem é o canto da traseira.
CARRO = (
    '<rect x="-330" y="21" width="336" height="5" rx="2.5" fill="url(#rastro)"/>'
    '<path d="M168 25 430-2V62L168 34z" fill="url(#farol)"/>'
    '<ellipse cx="86" cy="58" rx="92" ry="4.5" fill="#000" opacity=".55"/>'
    # carroceria
    '<path d="M3 43C1 36 1 26 4 20c2-3 6-4.500 12-5L33 13C44 4 57-1 76-1c21 0 33 5 47 15'
    "l22 4c13 2.500 23 6 25 12 1.500 5 1.500 10 0 14-1 2-3 3-6 3H8c-3 0-4.500-1-5-4z"
    '" fill="#f4f3f1"/>'
    # sombra da parte de baixo
    '<path d="M2 36h169.500c-.200 3-.700 6-1.500 8-1 2-3 3-6 3H8c-3 0-4.500-1-5-4-.500-2-.800-4.500-1-7z" fill="#c9c6c2"/>'
    # vidros
    '<path d="M42 14C51 6 61 3 74 3v12.500L43 16z" fill="#17181b"/>'
    '<path d="M78 3c17 0 27 4 38 12l-38 .500z" fill="#17181b"/>'
    # vinco, portas e maçanetas
    '<path d="M8 24c50-3 100-3 150 1" fill="none" stroke="#b9b6b2" stroke-width="1"/>'
    '<path d="M76 16v29M42 17c-3 8-2 14 3 20M118 16c3 8 3 18 0 28" fill="none" stroke="#b9b6b2" stroke-width="1"/>'
    '<path d="M62 21h8M98 21h8" stroke="#8f8c88" stroke-width="1.800" stroke-linecap="round"/>'
    '<path d="M112 14c0-4 7-5 9-1v3h-8z" fill="#dddad6"/>'
    # lanterna e farol
    '<path d="M4 20c5-2 11-2 17-1l-3 6-15 1c0-2 .300-4 1-6z" fill="#e3262c"/>'
    '<path d="M147 20c10 1 18 4 21 9l-13-1c-4-1-7-4-8-8z" fill="#fff" stroke="#8f8c88" stroke-width=".8"/>'
    + RODA.format(x=33)
    + RODA.format(x=139)
)


def fonte():
    arquivo = Path(__file__).with_name("archivo.woff2")
    return base64.b64encode(arquivo.read_bytes()).decode()


def gerar(calendario):
    semanas = calendario["weeks"]
    dias = [d for s in semanas for d in s["contributionDays"]]
    melhor = max(dias, key=lambda d: d["contributionCount"])
    maximo = max(melhor["contributionCount"], 1)
    terrenos, predios = desenhar_cidade(semanas, maximo)
    total = f"{calendario['totalContributions']:,}".replace(",", ".")
    sequencia = maior_sequencia(dias)
    dia_melhor = date.fromisoformat(melhor["date"])

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {LARGURA} {ALTURA}" width="{LARGURA}" height="{ALTURA}" role="img" aria-label="{total} contribuições no último ano, desenhadas como uma cidade à noite">
<defs>
<linearGradient id="ceu" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0b0b0c"/><stop offset=".72" stop-color="#1a0b0d"/><stop offset="1" stop-color="#0b0b0c"/></linearGradient>
<linearGradient id="farol"><stop offset="0" stop-color="#fff" stop-opacity=".5"/><stop offset=".5" stop-color="#fff" stop-opacity=".14"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<linearGradient id="rastro"><stop offset="0" stop-color="#e3262c" stop-opacity="0"/><stop offset="1" stop-color="#ff3b3f" stop-opacity=".9"/></linearGradient>
<clipPath id="borda"><rect width="{LARGURA}" height="{ALTURA}" rx="18"/></clipPath>
</defs>
<style>
@font-face{{font-family:Archivo;src:url(data:font/woff2;base64,{fonte()}) format("woff2")}}
text{{font-family:Archivo,"Segoe UI",Helvetica,Arial,sans-serif;fill:#a9a6a2}}
.p{{transform-box:fill-box;transform-origin:50% 100%;animation:sobe {CICLO}s linear infinite}}
.f{{fill:#fff;opacity:0;animation:brilha {CICLO}s linear infinite}}
.c{{transform:translate({LARGURA - 420}px,361px);animation:anda {CICLO}s linear infinite}}
.r{{animation:gira .7s linear infinite}}
@keyframes sobe{{0%{{transform:scaleY(.03);animation-timing-function:ease-out}}3%{{transform:scaleY(1.1)}}4.5%,94%{{transform:scaleY(1);animation-timing-function:ease-in}}97%,100%{{transform:scaleY(.03)}}}}
@keyframes brilha{{0%{{opacity:.95}}9%,100%{{opacity:0}}}}
@keyframes anda{{from{{transform:translate({CARRO_INICIO - 172}px,361px)}}to{{transform:translate({CARRO_FIM - 172}px,361px)}}}}
@keyframes gira{{to{{transform:rotate(360deg)}}}}
@media (prefers-reduced-motion:reduce){{.p,.f,.c,.r{{animation:none}}}}
</style>
<g clip-path="url(#borda)">
<rect width="{LARGURA}" height="{ALTURA}" fill="url(#ceu)"/>
<path d="{terrenos}" fill="#1f1d20"/>
{predios}
<g font-size="20">{desenhar_meses(semanas)}</g>
<rect y="356" width="{LARGURA}" height="84" fill="#151517"/>
<rect y="356" width="{LARGURA}" height="3" fill="#f4f3f1"/>
<path d="M0 427H{LARGURA}" stroke="#f4f3f1" stroke-opacity=".55" stroke-width="4" stroke-dasharray="46 34"/>
<g class="c">{CARRO}</g>
<text x="46" y="84" font-size="64" style="fill:#fff">{total}</text>
<text x="48" y="118" font-size="27">contribuições no último ano</text>
<g text-anchor="end" font-size="27"><text x="1154" y="58">Melhor dia: {maximo}, em {dia_melhor.day} de {MESES[dia_melhor.month - 1]}</text>
<text x="1154" y="94">Maior sequência: {sequencia} {"dia" if sequencia == 1 else "dias"}</text></g>
</g>
</svg>
"""


def main():
    opcoes = argparse.ArgumentParser(description=__doc__)
    opcoes.add_argument("--usuario")
    opcoes.add_argument("--entrada", help="JSON já baixado da API, para testar sem token")
    opcoes.add_argument("--saida", required=True)
    args = opcoes.parse_args()

    if args.entrada:
        dados = json.loads(Path(args.entrada).read_text(encoding="utf-8"))
    elif args.usuario:
        dados = buscar(args.usuario)
    else:
        opcoes.error("informe --usuario ou --entrada")

    saida = Path(args.saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(gerar(ler_calendario(dados)), encoding="utf-8")
    print(f"{saida}: {saida.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
