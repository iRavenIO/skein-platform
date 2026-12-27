"""Drivers that stand in for a model and a notebook: no network, and the same answer each time."""

from skein import Driver, Settings, capability, setting
from skein.sdk import DriverError


class Model(Driver):
    """Answers a prompt."""

    @capability(idempotent=True)
    def complete(self, prompt: str) -> str:
        """The answer of the model."""
        raise NotImplementedError


class EchoModel(Model):
    """Says the prompt again in capitals. Each prompt fails once."""

    class Config(Settings):
        model: str = setting(doc="The name of the model.")

    def complete(self, prompt: str) -> str:
        asked = (self.store.get(prompt) or 0) + 1
        self.store.put(prompt, asked)
        if asked == 1:
            raise DriverError("busy", kind="unavailable")
        self.usage(input_tokens=len(prompt.split()), output_tokens=5)
        return prompt.upper()


class SilentModel(EchoModel):
    """Never answers in time."""

    def complete(self, prompt: str) -> str:
        raise DriverError("no answer in time", kind="timeout")


class Notes(Driver):
    """Keeps notes."""

    @capability()
    def add(self, text: str) -> int:
        """Keep a note and give its length."""
        return len(text)
