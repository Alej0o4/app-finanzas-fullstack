# Fase 51 — Login con Google y correos deshabilitados

> **Estado:** pedida por el dueño (2026-12-28), implementada (2026-12-28).
> **Rama:** `worktree-deshabilitar-google-email`. Sin migración.
> **Origen:** repaso de los pendientes del dueño en `docs/TODO.md`.

## Problem Statement

Google Cloud bloqueó el cliente OAuth y ninguna dirección está enviando los correos de Oikos. El login ofrece un botón
que falla, promete correos que no llegan y no deja entrar a una cuenta nueva porque nadie puede verificarla.

## Solution

Las tres piezas quedan deshabilitadas, con el código intacto para retomarlas: login con Google, verificación de email y
"¿Olvidaste tu contraseña?".

## Implementation Decisions

- **D51-1 — Google se apaga con lo que ya existe (dueño).** Sin `GOOGLE_CLIENT_ID` ni `NEXT_PUBLIC_GOOGLE_CLIENT_ID` no
  hay botón y `/auth/google` responde `503`. Además, el layout de auth deja de cargar el SDK de Google.
- **D51-2 — Una variable para los dos flujos de correo (dueño).** `EMAIL_FLOWS_ENABLED`, `false` por defecto. Compose la
  pasa también al frontend. Es aparte de `EMAIL_PROVIDER`, que solo dice por dónde sale el correo.
- **D51-3 — Apagados:** el registro no manda correo, el login no exige verificar, y `password-reset/request` y
  `resend-verification` responden `503`, exista o no la cuenta.
- **D51-4 — `email_verified` no se toca.** Nadie comprobó ese correo. Al reactivar, esas cuentas deben verificarse.
- **D51-5 — Recuperación desde el servidor.** Un comando imprime el enlace de `/reset-password`, que sigue activo y
  conserva sus reglas: un solo uso, 45 min, cierra sesiones y revoca API keys.

## Testing Decisions

- **Backend:** `test_email_flows.py` prueba el default; el resto de la suite corre con la variable en `true`.
- **Frontend:** lint, tipos y las páginas `/login`, `/register` y `/forgot-password` del build con todo apagado.

## Out of Scope

- Borrar el código de Google o de correos, y recuperar el cliente OAuth.
- Cambiar la contraseña desde Ajustes.

## Orden de ejecución

1. [backend] Variable, login, registro, endpoints y enlace desde el servidor — D51-2 a D51-5.
2. [frontend] Login, `/forgot-password` y SDK de Google — D51-1, D51-2.
3. [infra] Compose, Dockerfile y `.env.example` — D51-2.
4. [docs] Contratos, changelog, roadmap, TODO y hechos operativos.
