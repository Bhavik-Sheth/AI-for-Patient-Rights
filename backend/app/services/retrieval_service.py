# Redirect to new Phase 5 retrieval service (backward compatibility shim)
from app.services.retrieval.retrieval_service import retrieval_service

__all__ = ["retrieval_service"]
