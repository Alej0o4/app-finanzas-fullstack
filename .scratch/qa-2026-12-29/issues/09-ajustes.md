# 09 — Ajustes menores

Status: resolved
Flujo: corto. Son cuatro bugs independientes, un commit por cada uno. Si alguno pide una decisión de diseño, sale a su propio
PR con el flujo completo.
Hallazgos: QA-057, QA-066, QA-067, QA-068.

## Qué hacer

- **QA-057:** el mes en curso termina al final del día de hoy en la zona del usuario, no en "ahora"
  (`app/core/periods.py`). Afecta a todos los que usan ese rango: revisar cada uno. Un gasto de mañana sigue sin contar.
- **QA-066:** `422` al pasar a tarjeta de crédito una cuenta con fondo de emergencia, y al desarchivar un fondo cuya cuenta ya
  es tarjeta (`api/accounts.py`, `_validar_cuenta_para_tipo` en `services/funds.py`).
- **QA-067:** tocar una notificación abre su destino, también con la app ya abierta (`frontend/public/sw.js`).
- **QA-068:** en zonas como America/Havana la serie de flujo pone un gasto en el día anterior; Bogotá no está afectada. Probar
  primero con una imagen más nueva de Postgres 16; si no basta, agrupar en Python en `api/dashboard.py`. Si se cambia la
  imagen, avisar en el PR que conviene un `pg_dump` antes de desplegar.

## Tests

- `backend/tests/test_qa_cifras.py`: `test_h4_*`, `test_h6_*` y `test_barrido_agregados_contra_python_puro_y_entre_si`.
- `backend/tests/test_qa_sobres.py`: `test_info_tipo_de_cuenta_a_credito_con_emergencia`, ajustado a la regla nueva.
- `.scratch/qa-2026-12-29/sw_test.js`, en la rama `qa/reproducciones-2026-12-29`.

## Docs

`BUSINESS_RULES.md` ("Zona horaria") y, por el `422` nuevo, los dos documentos de API.
