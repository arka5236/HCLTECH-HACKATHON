"""Shared Pydantic base. API bodies are camelCase on the wire, snake_case in Python."""

from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, PlainSerializer
from pydantic.alias_generators import to_camel

# Money is emitted as an exact decimal string ("1506000.00"), never a float — so no precision
# is lost on the wire and the frontend can format Indian digit grouping from a trustworthy value.
Money = Annotated[Decimal, PlainSerializer(lambda v: format(v, "f"), return_type=str)]


class CamelModel(BaseModel):
    """Serialises to camelCase; accepts either casing on input."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
