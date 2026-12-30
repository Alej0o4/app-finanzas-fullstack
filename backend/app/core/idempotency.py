"""Huella del contenido de una petición, para `Idempotency-Key` (Fases 10 y 58)."""

import hashlib
import json

from pydantic import BaseModel


def huella(datos: BaseModel) -> str:
    """sha256 del body ya validado. Calcularla antes de que el endpoint lo modifique."""
    return hashlib.sha256(json.dumps(datos.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()
