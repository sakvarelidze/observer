from __future__ import annotations

import ssl

try:
    from server.db import models  # type: ignore
except Exception:  # pragma: no cover
    models = None


def exception_message(exc: Exception) -> str:
    """Return a non-empty string describing *exc*.

    Certain exception types like :class:`asyncio.TimeoutError` have an empty
    string representation which leads to blank status messages in the UI.  This
    helper falls back to the exception class name when ``str(exc)`` is empty.
    """

    msg = str(exc)
    return msg if msg else exc.__class__.__name__


def ssl_ctx_for_monitor(m: "models.Monitor") -> ssl.SSLContext | bool:
    """Return an :class:`ssl.SSLContext` or ``False`` based on monitor settings.

    If ``m.tls_verify_mode`` is ``"insecure"`` or the legacy ``ignore_tls`` flag is
    true, ``False`` is returned to disable verification.  If ``tls_verify_mode`` is
    ``"presented_ca"`` and a custom CA is stored, the context is populated with it.
    Otherwise the default system context is returned.
    """

    mode = getattr(m, "tls_verify_mode", "system")
    if getattr(m, "ignore_tls", False) or mode == "insecure":
        return False
    ctx = ssl.create_default_context()
    if mode == "presented_ca" and getattr(m, "custom_ca_pem", None):
        ctx.load_verify_locations(cadata=m.custom_ca_pem)
        tf = getattr(ssl, "VERIFY_X509_TRUSTED_FIRST", 0)
        st = getattr(ssl, "VERIFY_X509_STRICT", 0)
        try:
            ctx.verify_flags = (ctx.verify_flags | tf) & (~st)
        except Exception:
            pass
    return ctx
