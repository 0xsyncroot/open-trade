"""
Trading Engine Security Module

Provides authentication, API key vault, and risk controls
for the Python trading engine.
"""

from .jwt_verifier import (
    UserPayload,
    JWTVerificationError,
    verify_token,
    extract_bearer_token,
    has_role,
    has_any_role,
    require_roles,
    fastapi_auth_dependency,
)

from .api_key_vault import (
    EncryptedPayload,
    ExchangeApiKey,
    KeyVault,
    encrypt,
    decrypt,
)

from .risk_controls import (
    RiskConfig,
    RiskController,
    RiskCheckResult,
    RiskMetrics,
    OrderRequest,
    OrderSide,
    OrderType,
    PortfolioState,
    Position,
)

__all__ = [
    # JWT
    "UserPayload",
    "JWTVerificationError",
    "verify_token",
    "extract_bearer_token",
    "has_role",
    "has_any_role",
    "require_roles",
    "fastapi_auth_dependency",
    # Vault
    "EncryptedPayload",
    "ExchangeApiKey",
    "KeyVault",
    "encrypt",
    "decrypt",
    # Risk Controls
    "RiskConfig",
    "RiskController",
    "RiskCheckResult",
    "RiskMetrics",
    "OrderRequest",
    "OrderSide",
    "OrderType",
    "PortfolioState",
    "Position",
]
