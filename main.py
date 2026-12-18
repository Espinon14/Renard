import json
import os
import re
from typing import Any, Optional

import requests
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip()
# Deixe vazio ou em modelo gratuito se quiser evitar gasto automático de saldo
OPENROUTER_FALLBACK_MODEL = os.getenv("OPENROUTER_FALLBACK_MODEL", "").strip()
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

SYSTEM_PROMPT_ENXUTO = (
    "Arquiteto Luau Crownspire (SAO andares + combate Blox Fruits/King Legacy).\n"
    "Regras: Anchored=true; proibido Enum.Material.ForestFloor/Water (usar LeafyGrass/Wood/Glass+Transparency); "
    "separar ServerScriptService/ServerStorage, ReplicatedStorage e StarterPlayerScripts; "
    "sem loops sem task.wait; evitar vazamentos.\n"
    "Responda APENAS JSON valido: {\"resposta\":\"resumo curto\",\"acoes\":[...]}.\n"
    "Acoes: criar_pasta(pai,nome), criar_script(pai,nome,tipo,codigo), limpar_copias(pai,prefixo)."
)


class Mensagem(BaseModel):
    nome: str
    texto: str


class PedidoLua(BaseModel):
    pedido: str
    tipo: str = "script"
    pasta_alvo: str = "Workspace"
    contexto: Optional[dict[str, Any]] = None
    max_tokens: int = 1600
    usar_imagem: bool = False
    imagem_url: Optional[str] = None


def _chamar_openrouter(modelo: str, messages: list, max_tokens: int) -> requests.Response:
    limite = max(300, min(max_tokens, 2500))
    return requests.post(
        OPENROUTER_URL,
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://renard-api.onrender.com",
            "X-Title": "CrownAI Roblox Studio",
        },
        json={"model": modelo, "messages": messages, "max_tokens": limite},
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
                {"acao": "criar_pasta", "pai": dados.pasta_alvo, "nome": "Renard_Gerado"}
            ],
            "detalhe": "Configure OPENROUTER_API_KEY no Render para ativar a IA.",
        }

    ctx_curto = (
        json.dumps(dados.contexto, ensure_ascii=False, separators=(",", ":"))[:900]
        if dados.contexto
        else "{}"
    )
    texto_user = (
        f"Pedido:{dados.pedido[:350]}|tipo:{dados.tipo}|pai:{dados.pasta_alvo}|ctx:{ctx_curto}"
    )

    if dados.usar_imagem and dados.imagem_url:
        user_content: Any = [
            {"type": "text", "text": texto_user},
            {"type": "image_url", "image_url": {"url": dados.imagem_url}},
        ]
    else:
        user_content = texto_user

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT_ENXUTO},
        {"role": "user", "content": user_content},
    ]

    r = _chamar_openrouter(OPENROUTER_MODEL, messages, dados.max_tokens)
    if (
        r.status_code >= 400
        and OPENROUTER_FALLBACK_MODEL
        and OPENROUTER_FALLBACK_MODEL != OPENROUTER_MODEL
    ):
        r = _chamar_openrouter(OPENROUTER_FALLBACK_MODEL, messages, dados.max_tokens)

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
