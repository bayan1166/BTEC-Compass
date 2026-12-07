"""Fixed diagnostic codes only: never log exception text or response bodies."""
import logging
import re

LOGGER = logging.getLogger("btec.diagnostics")
PROVIDER_STATUSES = frozenset({
    "INVALID_ARGUMENT", "FAILED_PRECONDITION", "PERMISSION_DENIED",
    "UNAUTHENTICATED", "RESOURCE_EXHAUSTED", "NOT_FOUND", "UNAVAILABLE",
    "INTERNAL", "DEADLINE_EXCEEDED", "CANCELLED", "UNKNOWN", "OUT_OF_RANGE",
    "UNIMPLEMENTED", "ABORTED", "ALREADY_EXISTS", "DATA_LOSS",
})
PROVIDER_REASONS = frozenset({
    "API_KEY_INVALID", "API_KEY_EXPIRED", "API_KEY_SERVICE_BLOCKED",
    "API_KEY_HTTP_REFERRER_BLOCKED", "API_KEY_IP_ADDRESS_BLOCKED",
    "SERVICE_DISABLED", "BILLING_DISABLED", "CONSUMER_INVALID",
    "ACCESS_TOKEN_SCOPE_INSUFFICIENT", "IAM_PERMISSION_DENIED",
    "RATE_LIMIT_EXCEEDED", "QUOTA_EXCEEDED", "SECURITY_POLICY_VIOLATED",
    "LOCATION_POLICY_VIOLATED", "MODEL_NOT_FOUND", "MODEL_NOT_SUPPORTED",
})


def provider_failure(exc, *, provider="gemini"):
    code = getattr(exc, "status_code", None)
    if not isinstance(code, int):
        code = getattr(exc, "code", None)
    code = code if type(code) is int and 100 <= code <= 599 else None
    body = getattr(exc, "response_json", None)
    body = body.get("error", body) if isinstance(body, dict) else {}
    body = body if isinstance(body, dict) else {}
    status = body.get("status")
    status = status if isinstance(status, str) and status in PROVIDER_STATUSES else "UNSPECIFIED"
    reason = "UNSPECIFIED"
    details = body.get("details", [])
    for detail in details if isinstance(details, list) else []:
        if isinstance(detail, dict):
            candidate = detail.get("reason")
            if isinstance(candidate, str) and candidate in PROVIDER_REASONS:
                reason = candidate
                break
    category = type(exc).__name__
    category = category if category in {
        "ClientError", "ServerError", "APIError", "ConnectError", "ConnectTimeout",
        "ReadError", "ReadTimeout", "WriteError", "WriteTimeout", "PoolTimeout",
        "ProxyError", "RemoteProtocolError", "LocalProtocolError",
        "ValidationError", "TypeError", "ValueError", "RuntimeError",
    } else "UNSPECIFIED"
    # No message, URL, headers, metadata, payload or exception interpolation.
    prefix = "BTEC_OPENAI_FAILURE" if provider == "openai" else "BTEC_GEMINI_FAILURE"
    LOGGER.warning(prefix + " http_status=%s provider_status=%s reason=%s category=%s",
                   code, status, reason, category)


def database_failure(exc=None, *, configured):
    state = getattr(exc, "sqlstate", None)
    state = state if isinstance(state, str) and re.fullmatch(r"[0-9A-Z]{5}", state) else "UNSPECIFIED"
    kind = type(exc).__name__
    kind = kind if kind in {
        "PoolTimeout", "PoolClosed", "OperationalError", "InterfaceError", "ProgrammingError",
        "IntegrityError", "UndefinedTable", "UndefinedColumn", "InvalidPassword",
        "InsufficientPrivilege", "ReadOnlySqlTransaction", "DuplicatePreparedStatement",
        "InvalidSqlStatementName", "QueryCanceled", "ConnectionTimeout",
    } else "DATABASE_ERROR"
    reason = "UNSPECIFIED"
    if state == "UNSPECIFIED" and kind in {"OperationalError", "InterfaceError", "ProgrammingError", "ConnectionTimeout"}:
        # Examine connection failures locally, emitting only a fixed category.
        # Neither the message nor any extracted substring may reach the logger.
        message = str(exc).lower()
        for fragment, label in (
            ("password authentication failed", "AUTHENTICATION_FAILED"),
            ("no password supplied", "PASSWORD_MISSING"),
            ("could not translate host name", "DNS_FAILURE"),
            ("name or service not known", "DNS_FAILURE"),
            ("certificate verify failed", "TLS_CERTIFICATE_REJECTED"),
            ("root certificate file", "TLS_CERTIFICATE_CONFIGURATION"),
            ("no pg_hba.conf entry", "HOST_ACCESS_REJECTED"),
            ("connection refused", "CONNECTION_REFUSED"),
            ("connection timed out", "CONNECTION_TIMEOUT"),
            ("timeout expired", "CONNECTION_TIMEOUT"),
            ("server closed the connection", "CONNECTION_CLOSED"),
            ("connection is closed", "CONNECTION_CLOSED"),
            ("ssl error", "TLS_FAILURE"),
            ("invalid connection option", "CONNECTION_CONFIG_INVALID"),
            ("invalid dsn", "CONNECTION_CONFIG_INVALID"),
            ('missing "="', "CONNECTION_CONFIG_INVALID"),
            ("too many clients", "CONNECTION_LIMIT"),
        ):
            if fragment in message:
                reason = label
                break
    LOGGER.warning("BTEC_DATABASE_FAILURE configured=%s sqlstate=%s category=%s reason=%s",
                   bool(configured), state, kind, reason)
