/**
 * Verificación de email y "olvidé mi contraseña" (Fase 51). Apagados salvo `true` explícito; se
 * hornea en el build y debe coincidir con `EMAIL_FLOWS_ENABLED` del backend.
 */
export const EMAIL_FLOWS_ENABLED = process.env.NEXT_PUBLIC_EMAIL_FLOWS_ENABLED === 'true';
