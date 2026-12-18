"""Market Scan Verify: NSE/BSE research workflow and statement-validation engine."""

from .scripts.fs_engine import FinancialStatementEngine, run_payload

__version__ = "0.1.1"

__all__ = ["FinancialStatementEngine", "run_payload", "__version__"]
