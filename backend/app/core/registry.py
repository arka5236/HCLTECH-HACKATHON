"""Import every ORM model so ``Base.metadata`` is complete.

Alembic's env and any ``create_all`` import this module to register all tables in one place.
"""

from app.ai import models as ai_models  # noqa: F401
from app.approval import models as approval_models  # noqa: F401
from app.audit import models as audit_models  # noqa: F401
from app.auth import models as auth_models  # noqa: F401
from app.catalogue import models as catalogue_models  # noqa: F401
from app.contract import models as contract_models  # noqa: F401
from app.core.db import Base
from app.invoice import models as invoice_models  # noqa: F401
from app.organization import models as organization_models  # noqa: F401
from app.purchase_order import models as purchase_order_models  # noqa: F401
from app.receipt import models as receipt_models  # noqa: F401
from app.requisition import models as requisition_models  # noqa: F401

__all__ = ["Base"]
