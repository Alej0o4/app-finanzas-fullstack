# Fase 56 — Sobres: cuotas y estado "pagado"

> **Estado:** aprobada por el dueño (2026-12-30, ticket `.scratch/qa-2026-12-29/issues/04-sobres.md`).
> **Rama:** `fase-56-sobres`. Backend y frontend, sin migración.

## Problema

La cuota del mes, la meta del fondo de emergencia y el estado "pagado" salen mal cuando un sobre paga gastos o se retira de él
(QA-048 y decisiones 4, 5, 7 y 8 del informe). Ningún saldo de cuenta está mal, y ninguno cambia con esta fase.

## Decisiones del dueño

- **D56-1 — Cuota del mes.** Cuenta solo aportes y retiros manuales, en todos los sobres. Pagar un gasto con el sobre, corregirlo o
  borrarlo no es aportar ni retirar.
- **D56-2 — Retiros.** Retirar ahorro de meses anteriores no infla la cuota: con aporte fijo de 100.000 y un retiro de 500.000 se
  piden 100.000. Reemplaza D47-3.
- **D56-3 — Promedio del fondo de emergencia.** Excluye solo la parte que cubrió el sobre. Tres meses de 1.200.000 con un gasto de
  900.000 cubierto en 100.000 dan 1.166.667. Reemplaza D11 de la Fase 36.
- **D56-4 — "Pagado".** Un sobre con meta está pagado si su saldo es 0 y lo gastado con él llega al 80 % de la meta. Sin meta sigue
  como antes, y con aporte mensual nunca lo está (D47-5).
- **D56-5 — Sobre archivado.** Al rebajar o borrar un gasto cuyo sobre está archivado se corrige lo aplicado. El dinero queda libre en
  la cuenta, no en el sobre. Reemplaza esa parte de D16 de la Fase 36.

## Decisiones del agente

- **D56-6 — Lo aportado este mes.** Se recorren los movimientos manuales del mes en orden y el acumulado nunca baja de 0: un retiro
  descuenta primero lo aportado antes en el mismo mes, y lo demás sale del ahorro viejo. Así, después de retirar 500.000, aportar 100.000
  cumple la cuota. *Alternativa:* topar el neto del mes en 0; se descartó porque ese aporte no contaría.
- **D56-7 — Con fecha objetivo, el mismo criterio.** Lo retirado se reparte entre los meses que quedan. *(Recomendación del ticket.)*
- **D56-8 — "Gastado con él" es el monto total del gasto,** no lo que salió del sobre. Un SOAT de 1.200.000 pagado con 900.000
  del sobre está pagado, aunque el sobre pusiera el 75 %.
- **D56-9 — Ciclo.** Sale de los movimientos, sin columna nueva. Se suman los gastos hasta que el sobre queda pagado; el primer aporte
  posterior empieza un ciclo en 0, salvo que se retire entero antes de gastar. Un sobre reutilizado cada año no arrastra lo del año pasado, y uno que se paga a cuotas sí las suma.
  *Alternativa:* cortar cada vez que vuelve a recibir aportes desde 0 (el ejemplo del ticket); se descartó porque cuatro pagos de
  300.000 sobre 1.200.000 nunca llegarían al 80 %.
- **D56-10 — Un gasto cuenta donde se enlazó.** Para el ciclo, cada gasto entra con su monto y su parte aplicada actuales en el momento
  del primer enlace. Corregirlo o borrarlo deja el estado como si se hubiera registrado bien.
- **D56-11 — Entrada que compensa.** Con el sobre archivado, la devolución (`adjustment` enlazado) va seguida de otro `adjustment` por
  el monto contrario, sin gasto y con nota. Lo aplicado baja y el saldo sigue en 0. La cuota cuenta solo `contribution` y `withdrawal`,
  así que ninguna de las dos la mueve.
- **D56-12 — Una sola regla de "pagado".** `FundResponse.is_paid`, calculado en el backend. El reparto y la interfaz la usan;
  `isFundPaid` desaparece.

## Límites aceptados

- Los gastos rebajados antes de esta fase con el sobre archivado conservan lo aplicado. Se corrigen solos al volver a editar el monto.
- El ciclo se calcula con la meta actual. Si un ciclo viejo no llegó al 80 % de la meta de hoy, sus gastos se siguen sumando.
- Con un anticipo pagado, la cuota sigue saliendo de `meta − saldo`: no descuenta lo ya gastado. No se pidió cambiarlo.
- Cambiar o quitar el sobre de un gasto cuyo sobre está archivado sigue siendo `409`.

## Contrato

`FundResponse.is_paid: bool` (también en el detalle). `required_contribution`, `target_amount` y `monthly_expense_avg` conservan
su forma y cambian de valor según D56-1 a D56-3.

## Pruebas

- Los tres casos de QA-048, y el control con aporte fijo.
- Retiros: de meses anteriores, del mes, aportar después de retirar; con aporte fijo y con fecha.
- Promedio con gasto cubierto en parte, del todo y con lo aplicado mayor que el gasto (dato viejo).
- "Pagado": anticipo, 80 % justo, cuotas, ciclo siguiente, gasto corregido, excedente pagado por la cuenta, aporte mensual, meta sin
  calcular.
- Archivado: rebajar, subir, borrar, desarchivar en el mismo mes. Saldo del sobre, de la cuenta y cifras del dashboard.
- Secuencia aleatoria contra un modelo, con la regla nueva de archivados.
- Frontend: el chip sale de `is_paid`. Navegador: tarjeta y detalle de un sobre con anticipo y de uno pagado.

## Orden de ejecución

1. `[backend]` Cuota, promedio, ciclo, archivados e `is_paid` en `services/funds.py` y `schemas/funds.py`, con pruebas (D56-1 a
   D56-12). Depende de: —
2. `[frontend]` Tipo e interfaz con `is_paid` (D56-12). Depende de: 1
3. `[docs]` `API_REFERENCE.md`, `API_CONTRACT.md`, `BUSINESS_RULES.md`, `hechos-por-fase.md`, notas en las specs 36 y 47, changelog,
   TODO y ticket (D56-1 a D56-12). Depende de: 1, 2
4. `[verif]` Navegador, `/run-tests`, revisión y `/analyze-spec 56 cierre`. Depende de: 2, 3
