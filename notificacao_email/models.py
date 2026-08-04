from dataclasses import dataclass, field


@dataclass
class EmailMessage:
    to: str | list[str]
    subject: str
    html: str
    from_email: str = ""
    from_name: str = ""
    reply_to: str = ""
    cc: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
