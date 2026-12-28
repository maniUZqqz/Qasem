"""مولدهای پیام: بدنهٔ پیام برای یک سرنخ چطور ساخته می‌شود.

Message generators: how the body of a message is produced for a lead.

Today there is exactly one, ``placeholder`` (the author's text with ``{city}`` style placeholders filled in).
The registry is the hook for a later AI writer: it registers a generator under its own name, a template names it
in ``MessageTemplate.generator``, and nothing else changes - the system still appends the sender block and the
opt-out line afterwards (see ``rendering.compose``), so a generator cannot drop them.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from . import rendering


@dataclass
class Generated:
    """ساختارِ دادهٔ «Generated» (dataclass)"""
    body: str
    subject: str = ""
    warnings: list[str] = field(default_factory=list)


class MessageGenerator(Protocol):
    """کلاسِ «MessageGenerator»

    متدها: generate.
    """
    name: str
    label: str

    # تولید (متدِ «generate»)
    #
    # ورودی: template, lead, channel=None؛ خروجی: Generated.
    def generate(self, template, lead, channel: str | None = None) -> Generated:
        """متنِ پیام را از روی قالب و مشخصاتِ سرنخ می‌سازد؛ هر سازنده (قالبی یا هوش مصنوعی) همین امضا را پیاده می‌کند."""
        ...


class PlaceholderGenerator:
    """مولدِ پیامِ ساده که قالب را با جای‌نگهدارها پر می‌کند (بدونِ هوش مصنوعی).

    متدها: generate.
    """
    name = "placeholder"
    label = "قالبِ ثابت با جاگذار"

    def generate(self, template, lead, channel: str | None = None) -> Generated:
        """تولید (متدِ «generate»)

        ورودی: template, lead, channel=None؛ خروجی: Generated.
        """
        from apps.growth_engine.compliance.models import GrowthSettings

        values = rendering.lead_values(lead, GrowthSettings.load())
        body = rendering.render(template.body, values)
        subject = rendering.render(template.subject, values)
        return Generated(body=body.text, subject=subject.text, warnings=[*body.warnings, *[w for w in subject.warnings if w not in body.warnings]])


_REGISTRY: dict[str, MessageGenerator] = {}


def register(generator: MessageGenerator) -> None:
    """ثبت (متدِ «register»)

    ورودی: generator؛ خروجی: None.
    """
    _REGISTRY[generator.name] = generator


def get(name: str) -> MessageGenerator:
    """The generator called ``name``; an unknown name falls back to ``placeholder`` (never to nothing)."""
    return _REGISTRY.get(name) or _REGISTRY["placeholder"]


def names() -> list[str]:
    """نامِ مولدهای ثبت‌شدهٔ پیام را برمی‌گرداند.

    خروجی: list[str].
    """
    return list(_REGISTRY)


register(PlaceholderGenerator())


def _takes_channel(generator) -> bool:
    """A generator written before channels existed has ``generate(template, lead)``: it is still called that way."""
    import inspect

    params = inspect.signature(generator.generate).parameters
    return "channel" in params or any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values())


def build_message(template, lead, settings_obj, channel: str | None = None) -> rendering.BuiltMessage:
    """The final message for ``lead``: generator output + the system's sender block and opt-out line (in the channel's form)."""
    generator = get(template.generator)
    generated = generator.generate(template, lead, channel) if _takes_channel(generator) else generator.generate(template, lead)
    return rendering.compose(generated.body, generated.subject, settings_obj, generated.warnings, channel, getattr(template, "language", "") or "fa")
