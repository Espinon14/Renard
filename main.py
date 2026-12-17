from fastapi import FastAPI

app = FastAPI()


@app.get("/")
def home():
    return {"status": "online", "mensagem": "A minha primeira API na nuvem"}


@app.get("/saudacao/{nome}")
def saudacao(nome: str):
    return {"ola": f"Oi, {nome}! Tudo certo?"}
