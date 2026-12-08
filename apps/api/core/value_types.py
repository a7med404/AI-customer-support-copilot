"""Value types shared by several features: a booking reference and money amounts, in their
canonical formats (docs/product/ticket-taxonomy.md#entities-canonical-list). [0-9] rather than
a digit class, which also matches non-ASCII digits."""

from typing import Annotated

from pydantic import StringConstraints

BookingReference = Annotated[str, StringConstraints(pattern=r"^PF-[0-9]{5}$")]
DecimalString = Annotated[str, StringConstraints(pattern=r"^-?[0-9]+(\.[0-9]+)?$")]
CurrencyCode = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
