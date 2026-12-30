from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    func,
    text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import false

from app.core.database import Base, SoftDeleteMixin


class User(Base, SoftDeleteMixin):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String, nullable=False)  # 🆕 nuevo campo
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=True)  # 🔁 antes: nullable=False — Fase 20 §20.3
    google_id = Column(String, unique=True, index=True, nullable=True)  # 🆕 Fase 20 §20.3
    preferred_currency = Column(String(3), default="COP")
    preferred_locale = Column(String(10), default="es-CO")
    preferred_theme = Column(String(10), default="dark")
    # Fase 14 §14.1.1: toggle opt-out (default=True) para el resumen semanal automático.
    weekly_summary_enabled = Column(Boolean, nullable=False, default=True)
    # Fase 46 (D46-18): apagado, el dashboard muestra solo `preferred_currency`.
    show_other_currencies = Column(Boolean, nullable=False, default=False, server_default=false())
    # Fase 44 (D44-1): semana ISO ("2026-W51") del último resumen generado. Vive aquí y no en
    # `notifications` porque borrar un aviso borra su fila, y el job reintenta cada hora.
    last_weekly_summary_period = Column(String(10), nullable=True)
    # Fase 34 §B1: zona IANA del usuario; única fuente para día/semana/mes de todo cálculo.
    timezone = Column(String(64), nullable=False, default="America/Bogota", server_default="America/Bogota")
    email_verified = Column(Boolean, nullable=False, default=False)
    monthly_income = Column(Numeric(14, 2), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    # default=func.now(): el INSERT del ORM puebla updated_at también en bases
    # migradas, donde la migración no pudo dejar DEFAULT en DB (SQLite no permite
    # ADD COLUMN con default no constante); server_default cubre create_all/tests.
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), default=func.now(), onupdate=func.now())

    accounts = relationship("Account", back_populates="owner")
    categories = relationship("Category", back_populates="owner")
    transactions = relationship("Transaction", back_populates="owner")
    budgets = relationship("Budget", back_populates="owner")


class Account(Base, SoftDeleteMixin):
    __tablename__ = "accounts"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    type = Column(String)
    balance = Column(
        Numeric(14, 2), default=0
    )  # 🔁 antes: Float  # saldo actual — sin cambios de nombre ni de semántica
    # Fase 16 §16.4: saldo de apertura, inmutable tras la creación de la cuenta. Ancla para
    # recalcular `balance` desde el historial de transacciones (ver reconciliar_cuenta).
    opening_balance = Column(Numeric(14, 2), nullable=False, default=0, server_default=text("0"))
    currency = Column(String(3), default="COP", nullable=False)
    highlighted = Column(Boolean, default=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), default=func.now(), onupdate=func.now())

    user_id = Column(Integer, ForeignKey("users.id"))
    owner = relationship("User", back_populates="accounts")
    transactions = relationship("Transaction", back_populates="account")


class Category(Base, SoftDeleteMixin):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    type = Column(String)
    icon = Column(String, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), default=func.now(), onupdate=func.now())
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    owner = relationship("User", back_populates="categories")
    transactions = relationship("Transaction", back_populates="category")
    budgets = relationship("Budget", back_populates="category")


class Transaction(Base, SoftDeleteMixin):
    __tablename__ = "transactions"
    id = Column(Integer, primary_key=True, index=True)
    amount = Column(Numeric(14, 2), nullable=False)  # 🔁 antes: Float
    currency = Column(String(3), default="COP", nullable=False)
    type = Column(String)
    date = Column(DateTime(timezone=True), server_default=func.now())
    description = Column(String, nullable=True)
    payment_method = Column(String(20), nullable=True)  # cash/card/transfer; valida el enum en schemas
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), default=func.now(), onupdate=func.now())

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False, index=True)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False, index=True)
    # Fase 52 (D52-5): ocurrencia de un recurrente que resolvió este movimiento. `SET NULL` (y no un
    # UPDATE previo, como las demás FK) para que borrar la regla no toque `updated_at`.
    recurring_rule_id = Column(
        Integer,
        ForeignKey("recurring_rules.id", name="fk_transactions_recurring_rule_id", ondelete="SET NULL"),
        nullable=True,
    )
    recurring_occurrence = Column(Date, nullable=True)

    owner = relationship("User", back_populates="transactions")
    account = relationship("Account", back_populates="transactions")
    category = relationship("Category", back_populates="transactions")

    __table_args__ = (Index("ix_transactions_user_id_date", "user_id", "date"),)


class Budget(Base, SoftDeleteMixin):
    __tablename__ = "budgets"
    id = Column(Integer, primary_key=True, index=True)
    amount_limit = Column(Numeric(14, 2), nullable=False)  # 🔁 antes: Float
    currency = Column(String(3), default="COP", nullable=False)
    month = Column(Integer, nullable=False)
    year = Column(Integer, nullable=False)
    is_recurring = Column(Boolean, nullable=False, default=False)
    # Fase 57 (D57-4): mayor umbral ya avisado (0, 80 o 100). Vive aquí y no en `notifications` porque
    # vaciar la bandeja borra esas filas.
    alerted_threshold = Column(Integer, nullable=False, default=0, server_default="0")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), default=func.now(), onupdate=func.now())

    user_id = Column(Integer, ForeignKey("users.id"))
    category_id = Column(Integer, ForeignKey("categories.id"))

    owner = relationship("User", back_populates="budgets")
    category = relationship("Category", back_populates="budgets")

    # Índice único PARCIAL (Decisión 6.2): las filas soft-deleted no ocupan slot de
    # unicidad — borrar un presupuesto y crear otro para la misma categoría/período
    # debe funcionar. Sustituye al UniqueConstraint de Fase 7.
    # Fase 17 §17.2.2: `currency` agregada al índice — permite un presupuesto por
    # (categoría, período) POR moneda, no uno total sin importar la moneda.
    __table_args__ = (
        Index(
            "uq_budgets_user_category_period_active",
            "user_id",
            "category_id",
            "month",
            "year",
            "currency",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
            sqlite_where=text("deleted_at IS NULL"),
        ),
    )


class Fund(Base):
    """Sobre virtual (Fase 35 §B1): dinero comprometido pero no gastado, una capa de asignación
    sobre una cuenta. No es una cuenta ni mueve dinero: el saldo es `SUM(fund_entries.amount)`.

    Sin `SoftDeleteMixin`: "archivar" (`status`) conserva el historial y exige saldo 0 (D4);
    `DELETE /funds/{id}` (Ajuste A1) borra el sobre y su libro en cualquier estado y saldo.
    `target_amount` XOR `target_months` lo garantiza un CHECK; `target_months` solo aplica al
    fondo de emergencia (lo valida el servicio).
    """

    __tablename__ = "funds"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    kind = Column(String(20), nullable=False)
    currency = Column(String(3), nullable=False)
    target_amount = Column(Numeric(14, 2), nullable=True)
    target_months = Column(Integer, nullable=True)
    target_date = Column(DateTime(timezone=True), nullable=True)
    # Fase 47 (D47-1): aporte mensual fijo; excluyente con `target_date` (lo valida el servicio).
    monthly_contribution = Column(Numeric(14, 2), nullable=True)
    status = Column(String(10), nullable=False, default="active", server_default="active")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), default=func.now(), onupdate=func.now())

    entries = relationship("FundEntry", back_populates="fund")

    __table_args__ = (
        CheckConstraint("kind IN ('annual_expense', 'emergency', 'goal')", name="ck_funds_kind"),
        CheckConstraint("status IN ('active', 'archived')", name="ck_funds_status"),
        CheckConstraint("target_amount IS NULL OR target_amount > 0", name="ck_funds_target_amount_positive"),
        CheckConstraint(
            "target_months IS NULL OR (target_months >= 1 AND target_months <= 60)", name="ck_funds_target_months_range"
        ),
        CheckConstraint("(target_amount IS NOT NULL) <> (target_months IS NOT NULL)", name="ck_funds_target_xor"),
        CheckConstraint(
            "monthly_contribution IS NULL OR monthly_contribution > 0", name="ck_funds_monthly_contribution_positive"
        ),
        Index("ix_funds_user_id_status", "user_id", "status"),
    )


class FundEntry(Base):
    """Libro append-only de un sobre (Fase 35 §B2): la API nunca actualiza filas; solo se borran
    en bloque al eliminar el sobre (Ajuste A1).

    `amount` con signo (aporte > 0, retiro < 0). `transaction_id` enlaza un gasto con el sobre
    (Fase 36): el gasto es un `withdrawal` y sus reajustes/devoluciones son `adjustment` con el
    mismo `transaction_id`; NULL en movimientos manuales. Sin UNIQUE (fund_id, period): permite
    aportes extra.
    """

    __tablename__ = "fund_entries"
    id = Column(Integer, primary_key=True, index=True)
    fund_id = Column(Integer, ForeignKey("funds.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    amount = Column(Numeric(14, 2), nullable=False)
    type = Column(String(12), nullable=False)
    occurred_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    period = Column(String(7), nullable=False)  # "YYYY-MM" en la zona del usuario
    transaction_id = Column(Integer, ForeignKey("transactions.id"), nullable=True)
    note = Column(String(200), nullable=True)
    idempotency_key = Column(String(255), nullable=True)  # Fase 53: solo aportes y retiros manuales

    fund = relationship("Fund", back_populates="entries")

    __table_args__ = (
        CheckConstraint("type IN ('contribution', 'withdrawal', 'adjustment')", name="ck_fund_entries_type"),
        CheckConstraint("amount <> 0", name="ck_fund_entries_amount_nonzero"),
        CheckConstraint(
            "(type <> 'contribution' OR amount > 0) AND (type <> 'withdrawal' OR amount < 0)",
            name="ck_fund_entries_sign",
        ),
        Index("ix_fund_entries_fund_id_occurred_at", "fund_id", "occurred_at"),
        # Fase 36 (D13): no único; "a lo sumo un sobre por transacción" lo garantiza el servicio.
        Index("ix_fund_entries_transaction_id", "transaction_id"),
        Index(
            "uq_fund_entries_user_key",
            "user_id",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
            sqlite_where=text("idempotency_key IS NOT NULL"),
        ),
    )


class HiddenCategory(Base):
    """Overlay por usuario "oculta para mí" sobre `Category` (Fase 18, Decisión Q1).

    No hereda `SoftDeleteMixin` a propósito: la existencia de la fila ES la señal — no hay
    un tercer estado que un booleano interno necesite representar, y "des-ocultar" es un
    DELETE real, no un borrado lógico (`docs/specs/fase_18_spec.md`, Decisión Q1).

    La PK es compuesta (user_id, category_id): una sola fila por par, y la idempotencia
    de `POST /categories/{id}/hide` depende de ese constraint. Sin `ondelete=` en las FKs,
    mismo patrón que el resto del archivo — es seguro porque ni `User` ni `Category` tienen
    ruta de borrado físico (ambas usan `SoftDeleteMixin`).
    """

    __tablename__ = "hidden_categories"
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    category_id = Column(Integer, ForeignKey("categories.id"), primary_key=True)
    hidden_at = Column(DateTime(timezone=True), server_default=func.now())


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id = Column(Integer, primary_key=True, index=True)
    token_hash = Column(String, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    owner = relationship("User", backref="refresh_tokens")


class PasswordResetToken(Base):
    """Token de un solo uso para recuperación de contraseña (ver docs/specs/fase_07_spec.md §2.1).

    Expiración corta (`security.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES`) porque es de alto
    riesgo si se filtra por email — a diferencia de `RefreshToken`, que dura 30 días.
    """

    __tablename__ = "password_reset_tokens"
    id = Column(Integer, primary_key=True, index=True)
    token_hash = Column(String, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    owner = relationship("User", backref="password_reset_tokens")


class EmailVerificationToken(Base):
    """Token de un solo uso para verificar el email en el registro (ver §2.2 del spec).

    Expiración más larga que `PasswordResetToken` (`security.EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS`)
    porque no es tan sensible como un reset de contraseña.
    """

    __tablename__ = "email_verification_tokens"
    id = Column(Integer, primary_key=True, index=True)
    token_hash = Column(String, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    owner = relationship("User", backref="email_verification_tokens")


class IdempotencyKey(Base):
    """Bitácora de reintentos seguros para POST /transactions (Fase 10, ROADMAP).

    No es una tabla polimórfica a propósito (Decisión 10.4.1 del spec de Fase 10): el
    alcance actual es un solo endpoint. Sin SoftDeleteMixin, mismo criterio que
    RefreshToken/PasswordResetToken/EmailVerificationToken (Decisión 6.3 de Fase 8):
    es bitácora técnica, no un dato de dominio que el usuario liste o borre.
    """

    __tablename__ = "idempotency_keys"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    key = Column(String(255), nullable=False)
    request_hash = Column(String(64), nullable=False)  # sha256 hex del payload canónico
    transaction_id = Column(Integer, ForeignKey("transactions.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("uq_idempotency_keys_user_key", "user_id", "key", unique=True),)


class Notification(Base):
    """Aviso persistido para la bandeja in-app (Fase 13 §13.5).

    Fuente única de avisos: tanto el motor de presupuestos (§13.3) como, en el futuro,
    el resumen semanal de Fase 14, insertan aquí. El envío push (§13.2) es un canal
    adicional sobre la misma fila, no una tabla paralela — evita que un aviso "exista"
    en push pero no en la bandeja, o viceversa.
    """

    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    type = Column(
        String(30), nullable=False
    )  # "budget_threshold_80" | "budget_threshold_100" (Fase 14 agrega "weekly_summary")
    title = Column(String(200), nullable=False)
    body = Column(String(500), nullable=False)
    # Referencia opcional a la entidad que originó el aviso, para que el frontend pueda
    # enlazar "Ver presupuesto" — nullable porque Fase 14 (resumen semanal) no apunta a
    # un presupuesto puntual.
    budget_id = Column(Integer, ForeignKey("budgets.id"), nullable=True)
    # `period_key` (Fase 14, p. ej. "2026-W37" vía `date.isocalendar()`) identifica el
    # período que originó un aviso sin ligarlo a una entidad de dominio como
    # `budget_id` — nullable porque las notificaciones de Fase 13 (alertas de
    # presupuesto) no tienen período semanal.
    period_key = Column(String(10), nullable=True)
    read_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    owner = relationship("User", backref="notifications")
    budget = relationship("Budget")

    # Decisión 13.3.2: la idempotencia "un aviso por umbral por período" es una garantía
    # de base de datos, no solo de aplicación — dos transacciones concurrentes que
    # empujan el mismo presupuesto sobre el 100% no pueden generar dos avisos. El índice
    # es PARCIAL (budget_id IS NOT NULL) porque las notificaciones de Fase 14 (resumen
    # semanal) no apuntan a un presupuesto y no deben ocupar slot de unicidad.
    __table_args__ = (
        Index("ix_notifications_user_id_created_at", "user_id", "created_at"),
        # Fase 14: un `weekly_summary` por usuario y semana ISO (Decisión 14.1.2).
        Index(
            "uq_notifications_user_type_period_active",
            "user_id",
            "type",
            "period_key",
            unique=True,
            postgresql_where=text("period_key IS NOT NULL"),
            sqlite_where=text("period_key IS NOT NULL"),
        ),
    )


class PushSubscription(Base):
    """Suscripción push de un navegador/dispositivo (Fase 13 §13.2).

    Un usuario puede tener varias filas (multi-dispositivo). Sin SoftDeleteMixin — una
    suscripción revocada por el navegador (410 Gone al enviar) se borra de verdad, no
    tiene valor histórico (Decisión 6.3 de Fase 8, mismo criterio que RefreshToken).
    """

    __tablename__ = "push_subscriptions"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    endpoint = Column(String(500), nullable=False)
    p256dh_key = Column(String(255), nullable=False)
    auth_key = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    owner = relationship("User", backref="push_subscriptions")

    # `endpoint` es único GLOBALMENTE (no por usuario): el estándar Web Push garantiza
    # un endpoint único por navegador/instalación — si el mismo endpoint se re-registra
    # (cierre de sesión y re-login en el mismo dispositivo), se actualiza la fila en vez
    # de duplicar (upsert por endpoint, Decisión 13.2.3 del spec).
    __table_args__ = (Index("uq_push_subscriptions_endpoint", "endpoint", unique=True),)


class ApiKey(Base):
    """API key personal revocable (Fase 16 §16.1). Habilita clientes que no pueden hacer el
    flujo OAuth2 password + refresh (Shortcuts de iOS/Android; en el futuro, la nota de voz
    de v1.2, ver backlog del ROADMAP).

    Sin scopes en v1 (Decisión 16.1.1): una API key tiene exactamente los mismos permisos
    que el JWT del mismo usuario — la autorización real ya vive en cada router, filtrada por
    `user_id` (ver `transactions.py`, `accounts.py`, etc.), no en el tipo de token. Agregar
    scopes ahora sería anticipar una necesidad no pedida por el ROADMAP.

    Sin SoftDeleteMixin, mismo criterio que `RefreshToken`/`PasswordResetToken`/
    `EmailVerificationToken`/`IdempotencyKey` (Decisión 16.1.1): es credencial/bitácora
    técnica, no un dato de dominio que el usuario liste como historial — "revocada" ya es un
    estado representable con `revoked_at`.
    """

    __tablename__ = "api_keys"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(100), nullable=False)  # etiqueta elegida por el usuario, ej. "Shortcut iPhone"
    key_hash = Column(String, nullable=False, index=True)  # sha256, mismo helper que RefreshToken
    # Primeros 12 caracteres de la key en texto plano — NO es secreto por sí solo (no tiene
    # entropía suficiente), solo permite distinguir keys en la lista sin volver a mostrar la
    # key completa (mismo patrón que un PAT de GitHub: "ghp_A1b2***"). Decisión 16.1.2.
    key_prefix = Column(String(12), nullable=False)
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    owner = relationship("User", backref="api_keys")

    __table_args__ = (Index("ix_api_keys_user_id_revoked_at", "user_id", "revoked_at"),)


class RecurringRule(Base):
    """Regla recurrente (Fase 37 §B1): propone una transacción cada vez que vence una ocurrencia.

    `start_date` es el ancla del calendario y `next_date` la próxima ocurrencia **no resuelta**
    (ambas son días de calendario en la zona del usuario, no instantes). La moneda no se guarda:
    es la de la cuenta. Sin `SoftDeleteMixin`: borrar la regla es un borrado real y no toca las
    transacciones ya confirmadas, que pierden el vínculo con ella (Fase 52).
    """

    __tablename__ = "recurring_rules"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False, index=True)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False)
    name = Column(String(100), nullable=False)
    # Fase 59 (D59-5): cargo del que salió la sugerencia, o su primer nombre. Renombrar la regla no lo cambia.
    source_name = Column(String(100), nullable=False)
    type = Column(String(10), nullable=False)
    amount = Column(Numeric(14, 2), nullable=False)
    frequency = Column(String(10), nullable=False)
    # Fase 46 (D46-6): sobre con el que se paga (solo gastos, misma cuenta). `None` = sin sobre.
    fund_id = Column(Integer, ForeignKey("funds.id", name="fk_recurring_rules_fund_id_funds"), nullable=True)
    start_date = Column(Date, nullable=False)
    next_date = Column(Date, nullable=False)
    status = Column(String(10), nullable=False, default="active", server_default="active")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), default=func.now(), onupdate=func.now())

    account = relationship("Account")
    category = relationship("Category")

    __table_args__ = (
        CheckConstraint("type IN ('income', 'expense')", name="ck_recurring_rules_type"),
        CheckConstraint("amount > 0", name="ck_recurring_rules_amount_positive"),
        CheckConstraint("frequency IN ('weekly', 'monthly', 'yearly')", name="ck_recurring_rules_frequency"),
        CheckConstraint("status IN ('active', 'paused')", name="ck_recurring_rules_status"),
        Index("ix_recurring_rules_user_id_status", "user_id", "status"),
    )


class Cdt(Base):
    """CDT (Fase 38 §B1): inversión a plazo fijo, módulo independiente del libro contable.

    Sin cuenta vinculada, crear, editar, redimir o borrar un CDT no mueve `Account.balance` (D1). `opened_on`, `maturity_on` y `redeemed_on` son días de calendario en la zona
    del usuario (D15). Sin `SoftDeleteMixin`: borrar es real (D10).
    """

    __tablename__ = "cdts"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String(100), nullable=False)
    currency = Column(String(3), nullable=False)
    principal = Column(Numeric(14, 2), nullable=False)
    rate_ea = Column(Numeric(7, 4), nullable=False)  # puntos porcentuales: 11.5 = 11,5 % E.A.
    opened_on = Column(Date, nullable=False)
    maturity_on = Column(Date, nullable=False)
    status = Column(String(10), nullable=False, default="active", server_default="active")
    redeemed_on = Column(Date, nullable=True)
    final_amount = Column(Numeric(14, 2), nullable=True)
    # Fase 54: su ingreso "Rendimientos", si se redimió con cuenta y hubo interés.
    income_transaction_id = Column(
        Integer,
        ForeignKey("transactions.id", name="fk_cdts_income_transaction_id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("principal > 0", name="ck_cdts_principal_positive"),
        CheckConstraint("rate_ea > 0 AND rate_ea <= 100", name="ck_cdts_rate_ea_range"),
        CheckConstraint("maturity_on > opened_on", name="ck_cdts_maturity_after_opened"),
        CheckConstraint("status IN ('active', 'redeemed')", name="ck_cdts_status"),
        CheckConstraint("final_amount IS NULL OR final_amount >= 0", name="ck_cdts_final_amount_nonneg"),
        CheckConstraint(
            "(status = 'redeemed') = (redeemed_on IS NOT NULL AND final_amount IS NOT NULL)",
            name="ck_cdts_redeemed_coherent",
        ),
        Index("ix_cdts_user_id_status", "user_id", "status"),
        Index("uq_cdts_income_transaction_id", "income_transaction_id", unique=True),
    )


class Transfer(Base):
    """Transferencia entre cuentas propias o entre una cuenta y un CDT (Fase 39 §B1).

    **No es flujo**: no crea filas en `Transaction` y ningún KPI, dona, Analítica, presupuesto ni
    alerta la lee. Solo mueve `Account.balance` vía `ledger.py`. Se persisten `amount_out` y
    `amount_in` (pueden diferir si cambia la moneda); la tasa es un dato derivado. Sin
    `SoftDeleteMixin`: borrar es real (D7).

    Sin `cdt_id`: ambas cuentas presentes y distintas. Con `cdt_id`: exactamente una cuenta
    (origen = constitución del CDT, destino = redención); un CDT tiene a lo sumo una de cada una
    (índices únicos parciales).
    """

    __tablename__ = "transfers"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    from_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)
    to_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)
    cdt_id = Column(Integer, ForeignKey("cdts.id"), nullable=True)
    amount_out = Column(Numeric(14, 2), nullable=False)
    currency_out = Column(String(3), nullable=False)
    amount_in = Column(Numeric(14, 2), nullable=False)
    currency_in = Column(String(3), nullable=False)
    date = Column(DateTime(timezone=True), nullable=False)
    description = Column(String(500), nullable=True)
    # Fase 58: solo si `POST /transfers/` llegó con `Idempotency-Key`. `request_hash` es la huella del envío
    # original, para reconocer un reintento aunque la transferencia se haya editado después.
    idempotency_key = Column(String(255), nullable=True)
    request_hash = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index(
            "uq_transfers_user_key",
            "user_id",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
            sqlite_where=text("idempotency_key IS NOT NULL"),
        ),
        CheckConstraint("amount_out > 0", name="ck_transfers_amount_out_positive"),
        CheckConstraint("amount_in > 0", name="ck_transfers_amount_in_positive"),
        CheckConstraint(
            "(cdt_id IS NULL AND from_account_id IS NOT NULL AND to_account_id IS NOT NULL "
            "AND from_account_id <> to_account_id) "
            "OR (cdt_id IS NOT NULL AND ((from_account_id IS NULL) <> (to_account_id IS NULL)))",
            name="ck_transfers_endpoints",
        ),
        Index("ix_transfers_user_id_date", "user_id", "date"),
        Index("ix_transfers_from_account_id", "from_account_id"),
        Index("ix_transfers_to_account_id", "to_account_id"),
        Index("ix_transfers_cdt_id", "cdt_id"),
        # A lo sumo una constitución y una redención por CDT (D3).
        Index(
            "uq_transfers_cdt_constitucion",
            "cdt_id",
            unique=True,
            postgresql_where=text("cdt_id IS NOT NULL AND from_account_id IS NOT NULL"),
            sqlite_where=text("cdt_id IS NOT NULL AND from_account_id IS NOT NULL"),
        ),
        Index(
            "uq_transfers_cdt_redencion",
            "cdt_id",
            unique=True,
            postgresql_where=text("cdt_id IS NOT NULL AND to_account_id IS NOT NULL"),
            sqlite_where=text("cdt_id IS NOT NULL AND to_account_id IS NOT NULL"),
        ),
    )
