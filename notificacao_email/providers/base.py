from abc import ABC, abstractmethod
from ..models import EmailMessage


class BaseProvider(ABC):
    @abstractmethod
    async def send(self, msg: EmailMessage) -> None:
        """Envia o e-mail. Deve lançar exceção em caso de falha."""
