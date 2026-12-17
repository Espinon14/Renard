from typing import Any, List, Optional
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()


class Mensagem(BaseModel):
    nome: str
    texto: str


class PedidoLua(BaseModel):
    pedido: str
    tipo: str = "script"
    pasta_alvo: str = "Workspace"
    contexto: Optional[dict[str, Any]] = None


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
    acoes: List[dict[str, Any]] = [
        {
            "acao": "criar_pasta",
            "pai": dados.pasta_alvo,
            "nome": "Renard_Gerado",
        },
        {
            "acao": "criar_script",
            "pai": f"{dados.pasta_alvo}.Renard_Gerado",
            "nome": "GeradorRota",
            "tipo": dados.tipo,
            "codigo": f'-- Gerado para: {dados.pedido}\nprint("Rota/estrutura pronta")',
        },
        {
            "acao": "limpar_copias",
            "pai": dados.pasta_alvo,
            "prefixo": "Copia_",
        },
    ]

    return {
        "status": "ok",
        "pedido": dados.pedido,
        "pasta_alvo": dados.pasta_alvo,
        "acoes": acoes,
    }
