from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()


class Mensagem(BaseModel):
    nome: str
    texto: str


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
