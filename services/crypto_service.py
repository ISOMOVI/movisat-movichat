import logging
from cryptography.fernet import Fernet, InvalidToken
from config import settings

log = logging.getLogger("crypto")
_fernet: Fernet | None = None


def _get_fernet() -> Fernet:
    global _fernet
    if _fernet is None:
        _fernet = Fernet(settings.encryption_key.encode())
    return _fernet


def encrypt_key(raw: str) -> str:
    return _get_fernet().encrypt(raw.encode()).decode()


def decrypt_key(encrypted: str) -> str:
    try:
        return _get_fernet().decrypt(encrypted.encode()).decode()
    except InvalidToken:
        log.error(
            "decrypt_key: ENCRYPTION_KEY não bate com o valor armazenado — "
            "chave trocada ou dado corrompido. Sub precisa ser re-cadastrado."
        )
        raise ValueError("Chave WESO não pode ser decifrada — verifique ENCRYPTION_KEY")
    except Exception as e:
        log.error(f"decrypt_key: falha inesperada: {type(e).__name__}: {e}")
        raise
