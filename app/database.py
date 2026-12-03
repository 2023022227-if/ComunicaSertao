"""
Configuração da conexão com o Banco de Dados através do SQLAlchemy.
Por padrão utiliza SQLite (arquivo local comunicasertao.db).
Para utilizar PostgreSQL no futuro, basta alterar a DATABASE_URL.
"""

import os
from app import config  # noqa: F401  (carrega o arquivo .env antes de ler as variáveis abaixo)
from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

# URL do banco. No futuro, pode vir de variável de ambiente (ex: DATABASE_URL do PostgreSQL)
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./comunicasertao.db")

# Criação do motor (engine) do banco
engine = create_engine(
    DATABASE_URL, 
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
)

# No SQLite, as chaves estrangeiras só são conferidas se esta opção for ligada em cada conexão.
# Assim, não é possível criar uma ocorrência apontando para um cliente que não existe.
if "sqlite" in DATABASE_URL:
    @event.listens_for(engine, "connect")
    def _ligar_chaves_estrangeiras(conexao, _registro):
        cursor = conexao.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

# Fábrica de sessões do banco de dados
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Classe Base para a criação das tabelas (Models)
Base = declarative_base()


def get_db():
    """
    Função geradora (dependência do FastAPI) que abre uma conexão
    com o banco e garante seu fechamento após a requisição.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
