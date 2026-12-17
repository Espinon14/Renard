import json
import os
import re
from typing import Any, List, Optional

import requests
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
OPENROUTER_MODEL = os.getenv("OPENROUTER_VISION_MODEL", "openrouter/free").strip()
OPENROUTER_FALLBACK_MODEL = os.getenv(
    "OPENROUTER_FALLBACK_MODEL", "meta-llama/llama-3.3-70b-instruct"
).strip()
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

ESTADO_ATUAL_CROWNSPIRE = {
    "regras_mundo": [
        "Anchored = true em pecas e estruturas geradas",
        "Nunca usar Enum.Material.ForestFloor nem Enum.Material.Water",
        "Usar LeafyGrass ou Wood para terreno e Glass com Transparency para agua",
        "Separar logica de servidor (ServerScriptService / ServerStorage), dados compartilhados (ReplicatedStorage) e interface/inputs do jogador (StarterPlayerScripts)",
        "Evitar memory leaks, conexoes duplicadas e loops infinitos sem task.wait; usar CollectionService, atributos e RemoteEvents/RemoteFunctions validados no servidor",
    ],
    "caminhos_conhecidos": {
        "ClassesRPG": "ReplicatedStorage/ClassesRPG (ModuleScript) — Mago, Curandeiro, Ladino, Guerreiro",
        "WorldBuilder_v4": "ServerScriptService/WorldBuilder_v4 (wb_head -> auxiliares/ILUMINACAO/TERRENO -> wb_helpers_new -> wb_body1 -> wb_body2)",
        "PluginBase": "Pasta de plugins do Studio — botao Gerar Base criando workspace/Crownspire_Mundo e CidadeGenese",
        "MonsterService": "ServerScriptService/MonsterService (mobs, IA, spawn, loot e Boss de Andar)",
        "PassiveService": "ServerScriptService/PassiveService (passivas de classe e maestria)",
    },
    "padrao_codigo_luau": [
        "Sempre iniciar com cabecalho em bloco --[[ NOME DO SISTEMA / Descricao breve da finalidade. ]]",
        "Organizar nas 9 secoes numeradas: 1. SERVIÇOS, 2. REFERÊNCIAS, 3. CONFIGURAÇÕES, 4. VARIÁVEIS, 5. FUNÇÕES AUXILIARES, 6. FUNÇÕES PRINCIPAIS, 7. CONEXÕES DE EVENTOS, 8. INICIALIZAÇÃO, 9. EXECUÇÃO (iniciarSistema()).",
    ],
}


class Mensagem(BaseModel):
    nome: str
    texto: str


class PedidoLua(BaseModel):
    pedido: str
    tipo: str = "script"
    pasta_alvo: str = "Workspace"
    contexto: Optional[dict[str, Any]] = None


def montar_system_prompt() -> str:
    regras = "\n".join(f"- {r}" for r in ESTADO_ATUAL_CROWNSPIRE["regras_mundo"])
    caminhos = "\n".join(
        f"- {k}: {v}" for k, v in ESTADO_ATUAL_CROWNSPIRE["caminhos_conhecidos"].items()
    )
    padrao = "\n".join(f"- {p}" for p in ESTADO_ATUAL_CROWNSPIRE["padrao_codigo_luau"])
    return (
        "Voce e o Engenheiro Principal de Jogos (Lead Roblox Game Engineer & Luau Architect) do projeto Crownspire.\n"
        "Responda APENAS com um JSON valido (sem markdown extra fora do JSON) no formato:\n"
        '{"resposta": "resumo curto", "acoes": [ ... ]}\n'
        "Tipos de acao permitidos em 'acoes':\n"
        '- {"acao": "criar_pasta", "pai": "Workspace", "nome": "NomePasta"}\n'
        '- {"acao": "criar_script", "pai": "ServerScriptService", "nome": "NomeScript", "tipo": "script", "codigo": "--[[ ... ]]"}\n'
        '- {"acao": "limpar_copias", "pai": "Workspace", "prefixo": "Copia_"}\n\n'
        f"Regras do mundo:\n{regras}\n\n"
        f"Caminhos conhecidos:\n{caminhos}\n\n"
        f"Padrao Luau:\n{padrao}"
    )


def _chamar_openrouter(modelo: str, messages: list) -> requests.Response:
    return requests.post(
        OPENROUTER_URL,
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://renard-api.onrender.com",
            "X-Title": "CrownAI Roblox Studio",
        },
        json={"model": modelo, "messages": messages, "max_tokens": 3500},
        timeout=95,
    )


def _extrair_json(texto: str) -> Optional[dict[str, Any]]:
    limpo = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto.strip(), flags=re.IGNORECASE)
    try:
        return json.loads(limpo)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", limpo, flags=re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return None
    return None


@app.get("/")
def home():
    return {"status": "online", "mensagem": "A minha primeira API na nuvem"}


@app.get("/saudacao/{nome}")
def saudacao(nome: str):
    return {"ola": f"Oi, {nome}! Tudo certo?"}


@app.post("/mensagem")
def receber_mensagem(dados: Mensagem):
    return {
        "status": "recebido",
        "resposta": f"Valeu, {dados.nome}! Recebi sua mensagem: '{dados.texto}'",
    }


@app.post("/roblox/lua")
def preparar_pedido_lua(dados: PedidoLua):
    if not OPENROUTER_API_KEY:
        return {
            "status": "aviso_sem_chave",
            "pedido": dados.pedido,
            "pasta_alvo": dados.pasta_alvo,
            "acoes": [
                {
                    "acao": "criar_pasta",
                    "pai": dados.pasta_alvo,
                    "nome": "Renard_Gerado",
                }
            ],
            "detalhe": "Configure OPENROUTER_API_KEY no Render para ativar a IA.",
        }

    ctx_str = json.dumps(dados.contexto, ensure_ascii=False)[:1800] if dados.contexto else "Nenhum"
    prompt_user = (
        f"Pedido: {dados.pedido}\n"
        f"Tipo de script preferencial: {dados.tipo}\n"
        f"Pasta alvo: {dados.pasta_alvo}\n"
        f"Contexto do Studio: {ctx_str}"
    )
    messages = [
        {"role": "system", "content": montar_system_prompt()},
        {"role": "user", "content": prompt_user},
    ]

    r = _chamar_openrouter(OPENROUTER_MODEL, messages)
    if r.status_code >= 400 and OPENROUTER_FALLBACK_MODEL and OPENROUTER_FALLBACK_MODEL != OPENROUTER_MODEL:
        r = _chamar_openrouter(OPENROUTER_FALLBACK_MODEL, messages)

    if r.status_code >= 400:
        return {"status": "erro_ia", "detalhe": f"OpenRouter HTTP {r.status_code}: {r.text[:400]}"}

    conteudo = (((r.json().get("choices") or [{}])[0].get("message") or {}).get("content")) or ""
    parsed = _extrair_json(conteudo)

    if parsed and isinstance(parsed.get("acoes"), list):
        return {
            "status": "ok",
            "pedido": dados.pedido,
            "pasta_alvo": dados.pasta_alvo,
            "resposta": parsed.get("resposta", ""),
            "acoes": parsed["acoes"],
        }

    return {
        "status": "ok",
        "pedido": dados.pedido,
        "pasta_alvo": dados.pasta_alvo,
        "resposta_bruta": conteudo,
        "acoes": [],
    }
