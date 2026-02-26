from dataclasses import dataclass
from uuid import uuid4


@dataclass
class CallRequestResult:
    external_call_id: str
    status: str


class BaseCallProvider:
    def place_probe_call(self, *, masked_phone: str, caller_id: str, listing_id: int) -> CallRequestResult:
        raise NotImplementedError


class StubCallProvider(BaseCallProvider):
    def place_probe_call(self, *, masked_phone: str, caller_id: str, listing_id: int) -> CallRequestResult:
        return CallRequestResult(
            external_call_id=f"stub-{uuid4()}",
            status="queued",
        )


def get_call_provider(name: str) -> BaseCallProvider:
    if name.lower() == "stub":
        return StubCallProvider()
    raise ValueError(f"Unsupported call provider: {name}")

