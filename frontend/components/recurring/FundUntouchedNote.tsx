/** La regla usa un sobre y el movimiento elegido no: enlazar no lo descuenta (Fase 52, D52-7). */
export default function FundUntouchedNote({ fundName }: { fundName: string }) {
  return (
    <p className="border-warning/30 bg-warning/10 text-text rounded-xl border p-3 text-sm">
      Esta regla se paga con el sobre «{fundName}», pero este gasto no salió de él. El sobre no
      cambia; para descontarlo, edita el gasto y elige el sobre.
    </p>
  );
}
