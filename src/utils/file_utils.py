import os
import re


def pegar_nome_jogo(path: str) -> str:
    nome = os.path.basename(path)
    nome = os.path.splitext(nome)[0]
    nome = nome.replace("_", " ")
    nome = re.sub(r"\s+", " ", nome).strip()
    return nome


def normalizar_nome_busca(nome: str) -> str:
    """Remove ruído comum de nomes de executáveis para melhorar a busca."""
    nome = re.sub(r"\s+", " ", nome).strip()
    nome = re.sub(
        r"(?i)\b(win64|win32|shipping|launcher|game|final)\b",
        "",
        nome,
    )
    return re.sub(r"\s+", " ", nome).strip()