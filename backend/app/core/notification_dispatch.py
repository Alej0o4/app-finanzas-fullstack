"""Helper compartido de notificación/push (Fase 14 §14.2, Decisión 14.2.1).

Extraído de `budget_alerts.py` (que era, de facto, utilidades compartidas disfrazadas de
módulo de un solo propósito — `dashboard.py` ya importaba `spent_por_categoria_y_moneda` de
ahí). Ahora tanto el motor de presupuestos (Fase 13) como el resumen semanal (Fase 14)
persisten avisos en `notifications` y disparan el push sobre la misma fila.
"""

import json
import logging
import os

from fastapi import BackgroundTasks
from pywebpush import WebPushException, webpush
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models import models

logger = logging.getLogger(__name__)


def crear_y_enviar_notificacion(
    db: Session,
    *,
    user_id: int,
    type: str,
    title: str,
    body: str,
    budget_id: int | None = None,
    period_key: str | None = None,
    background_tasks: BackgroundTasks | None = None,
) -> models.Notification:
    """Persiste el aviso en la bandeja in-app y dispara el push sobre la misma fila
    (Decisión 13.2.3, ahora compartida entre el motor de presupuestos y el resumen
    semanal). Con `background_tasks` (dentro de una petición) el push sale después de
    responder (Fase 50, D50-11); sin él, en el momento. Un fallo aquí es un fallo del caller:
    este helper no atrapa excepciones de escritura en `notifications`, solo las de envío
    push (ver `enviar_push`)."""
    notificacion = models.Notification(
        user_id=user_id,
        type=type,
        title=title,
        body=body,
        budget_id=budget_id,
        period_key=period_key,
    )
    db.add(notificacion)
    # El id se lee antes del commit: después exigiría otra consulta, y si fallara el aviso quedaría sin push.
    db.flush()
    notificacion_id = notificacion.id
    db.commit()
    if background_tasks is None:
        enviar_push(db, notificacion)
    else:
        # FastAPI cierra `get_db` después de las tareas de fondo: sin esto la sesión de la petición
        # retendría su conexión mientras dura el envío.
        background_tasks.add_task(db.rollback)
        background_tasks.add_task(enviar_push_en_segundo_plano, notificacion_id)
    return notificacion


def enviar_push_en_segundo_plano(notificacion_id: int) -> None:
    """Envío posterior a la respuesta, con sesión propia. Nunca propaga: no queda nadie que
    atienda el error, y cortaría las tareas de fondo siguientes."""
    try:
        if _config_vapid() is None:
            return
        db = SessionLocal()
        try:
            notificacion = db.get(models.Notification, notificacion_id)
            if notificacion is not None:
                enviar_push(db, notificacion)
        finally:
            db.close()
    except Exception:
        logger.exception("Error al enviar el push del aviso %s", notificacion_id)


def _config_vapid() -> tuple[str, str] | None:
    """`(clave_privada, subject)`, o `None` (con log) si VAPID no está completo."""
    public_key = os.getenv("VAPID_PUBLIC_KEY")
    private_key = os.getenv("VAPID_PRIVATE_KEY")
    subject = os.getenv("VAPID_SUBJECT")
    if not public_key or not private_key or not subject:
        logger.warning(
            "VAPID no configurado (faltan VAPID_PUBLIC_KEY/VAPID_PRIVATE_KEY/VAPID_SUBJECT) — "
            "push no enviado; el aviso queda en la bandeja in-app"
        )
        return None
    return private_key, subject


def enviar_push(db: Session, notificacion: models.Notification) -> None:
    """Envía el aviso por Web Push a todas las suscripciones del usuario.

    Fallo silencioso con log si VAPID no está configurado (mismo criterio que
    `app/core/email.py` con SMTP): NUNCA debe romper la creación de transacciones —
    el aviso ya quedó en la bandeja in-app y el push es un canal adicional.
    Cada suscripción se envuelve en su propio try/except (Decisión 13.2.3): una
    suscripción caducada (WebPushException 404/410) se borra y se continúa con las
    demás; el resto de fallos solo se loguean.
    """
    config = _config_vapid()
    if config is None:
        return
    private_key, subject = config

    suscripciones = (
        db.query(models.PushSubscription).filter(models.PushSubscription.user_id == notificacion.user_id).all()
    )
    if not suscripciones:
        return

    # Fase 14 (§14.5): el push deep-linkea al destino según el tipo de aviso. Las
    # alertas de presupuesto (Fase 13) apuntan a /budgets; el resumen semanal al home.
    url = "/budgets" if notificacion.type != "weekly_summary" else "/"

    payload = json.dumps(
        {
            "title": notificacion.title,
            "body": notificacion.body,
            "budget_id": notificacion.budget_id,
            "url": url,
        }
    )

    for suscripcion in suscripciones:
        try:
            webpush(
                subscription_info={
                    "endpoint": suscripcion.endpoint,
                    "keys": {"p256dh": suscripcion.p256dh_key, "auth": suscripcion.auth_key},
                },
                data=payload,
                vapid_private_key=private_key,
                vapid_claims={"sub": subject},
                # El push es un canal adicional, best-effort (Decisión 13.2.3): un push service
                # colgado no debe retener indefinidamente al worker que lo envía.
                timeout=5,
            )
        except WebPushException as exc:
            status = exc.response.status_code if exc.response is not None else None
            if status in (404, 410):
                # Suscripción caducada/revocada por el navegador: se limpia esa fila
                # específica y se sigue con las demás (Decisión 13.2.3).
                logger.warning(
                    "Suscripción push %s eliminada por respuesta %s del push service",
                    suscripcion.id,
                    status,
                )
                db.delete(suscripcion)
                db.commit()
            else:
                logger.exception("Error WebPush al enviar a la suscripción %s", suscripcion.id)
        except Exception:
            logger.exception("Error al enviar push a la suscripción %s", suscripcion.id)
