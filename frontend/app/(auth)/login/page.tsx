'use client';

import { useState, useRef, useSyncExternalStore, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import { ArrowRight, Wallet } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { EMAIL_FLOWS_ENABLED } from '@/lib/features';
import { queryKeys } from '@/lib/queryKeys';
import { getPostLoginDestination } from '@/lib/postLoginDestination';
import Input from '@/components/ui/Input';
import Button from '@/components/ui/Button';
import GoogleAuthButton from '@/components/auth/GoogleAuthButton';
import type { UserResponse } from '@/types/api';

const sinSuscripcion = () => () => {};

/**
 * Los avisos son lo único que depende de la URL: `useSearchParams` obliga a un `<Suspense>` que no
 * se prerenderiza, así que se aísla aquí para que el formulario llegue en el HTML.
 */
function LoginNotices() {
  const searchParams = useSearchParams();
  const registered = searchParams.get('registered');
  const resetSuccess = searchParams.get('reset');

  return (
    <>
      {/* Mensaje de éxito post-registro */}
      {registered === 'true' && (
        <div
          role="status"
          aria-live="polite"
          aria-atomic="true"
          className="bg-success/10 border-success/20 text-success mb-6 rounded-xl border p-3 text-center text-sm"
        >
          {EMAIL_FLOWS_ENABLED
            ? 'Cuenta creada. Revisa tu correo para verificar tu cuenta antes de iniciar sesión.'
            : 'Cuenta creada. Ya puedes iniciar sesión.'}
        </div>
      )}

      {/* Mensaje de éxito post-restablecimiento de contraseña */}
      {resetSuccess === 'true' && (
        <div
          role="status"
          aria-live="polite"
          aria-atomic="true"
          className="bg-success/10 border-success/20 text-success mb-6 rounded-xl border p-3 text-center text-sm"
        >
          Contraseña actualizada exitosamente. Ahora puedes iniciar sesión.
        </div>
      )}
    </>
  );
}

export default function LoginPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [isLoading, setIsLoading] = useState(false);
  // El formulario llega en el HTML: antes de hidratar, un envío nativo recargaría la página y
  // borraría lo escrito. Un botón de envío deshabilitado también frena Enter.
  const hydrated = useSyncExternalStore(
    sinSuscripcion,
    () => true,
    () => false
  );
  const [error, setError] = useState<string | null>(null);
  const [needsVerification, setNeedsVerification] = useState(false);
  const [resendState, setResendState] = useState<'idle' | 'sending' | 'sent'>('idle');
  // Fase 12 §12.8: errores por campo (no globo nativo del navegador) + foco en el primero.
  const [fieldErrors, setFieldErrors] = useState<{ email?: string; password?: string }>({});
  // Los campos no son controlados: el formulario se ve antes de hidratar, y un input controlado
  // borraría en el siguiente render lo que se escribió o autocompletó en ese lapso. El valor se lee
  // del DOM. Siguen sin `name` para que un envío nativo (sin JS) no lleve datos a la URL.
  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);

  const handleResendVerification = async () => {
    setResendState('sending');
    try {
      await api.post('auth/resend-verification', { email: emailRef.current?.value ?? '' });
    } finally {
      // Enumeration-safe en el backend: siempre 200. Mostramos éxito sin importar el resultado.
      setResendState('sent');
    }
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNeedsVerification(false);
    setResendState('idle');

    const username = emailRef.current?.value ?? '';
    const password = passwordRef.current?.value ?? '';

    const errors: typeof fieldErrors = {};
    if (!/^\S+@\S+\.\S+$/.test(username)) errors.email = 'Ingresa un correo válido.';
    if (!password) errors.password = 'Ingresa tu contraseña.';
    setFieldErrors(errors);

    if (errors.email) return emailRef.current?.focus();
    if (errors.password) return passwordRef.current?.focus();

    setIsLoading(true);

    try {
      // OAuth2 exige enviar los datos como URLSearchParams (x-www-form-urlencoded)
      const formData = new URLSearchParams();
      formData.append('username', username);
      formData.append('password', password);

      // Petición al backend
      await api.post('auth/login', formData, {
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
        },
      });

      // Fase 26 (Decisión F3): ya no se guardan tokens en localStorage — el Set-Cookie de
      // la respuesta de login deja la sesión lista (access_token/refresh_token HttpOnly +
      // csrf_token legible por JS). El body sigue trayendo los tokens para clientes
      // no-browser, pero el frontend ya no los toca.

      // Fase 19 §19.1.4/19.1.5: la Decisión 10.1.4 de Fase 10 ("login siempre redirige a
      // /capture") queda resuelta aquí — un usuario recurrente con 2+ transacciones va
      // directo al dashboard (raíz `/`). Fallback a /capture si el fetch falla (no bloquear
      // el login por una pieza no crítica, mismo criterio que el envío de email de
      // verificación). Fase 31 F5: el criterio de destino vive en un helper compartido con
      // GoogleAuthButton, así las dos formas de entrar se comportan igual (QA-005).
      try {
        const meResponse = await api.get('users/me');
        const user = meResponse.data as UserResponse;
        queryClient.setQueryData(queryKeys.currentUser(), user); // evita refetch en destino
        router.push(getPostLoginDestination(user));
      } catch {
        router.push('/capture');
      }
    } catch (err: unknown) {
      const error = err as {
        response?: { status?: number; data?: { detail?: string | { code?: string } } };
      };
      const detail = error.response?.data?.detail;
      if (typeof detail === 'object' && detail?.code === 'EMAIL_NOT_VERIFIED') {
        setNeedsVerification(true);
        setError('Tu correo todavía no está verificado. Revisa tu bandeja de entrada.');
      } else if (error.response?.status === 401 || error.response?.status === 403) {
        setError('Credenciales inválidas. Por favor revisa tus datos.');
      } else {
        setError('Error de conexión. Inténtalo más tarde.');
      }
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="bg-surface border-border/70 shadow-background/40 w-full max-w-md rounded-3xl border p-8 shadow-2xl">
      {/* Cabecera */}
      <div className="mb-8 flex flex-col items-center">
        <div className="bg-primary/10 text-primary mb-4 flex h-12 w-12 items-center justify-center rounded-full">
          <Wallet size={24} />
        </div>
        <h1 className="text-text font-sans text-2xl font-bold tracking-tight">
          Bienvenido a Oikos
        </h1>
        <p className="text-text-muted mt-1 text-center text-sm">Ingresa a tu entorno financiero</p>
      </div>

      <Suspense fallback={null}>
        <LoginNotices />
      </Suspense>

      {/* Mensaje de Error */}
      {error && (
        <div
          role="status"
          aria-live="polite"
          aria-atomic="true"
          className="bg-danger/10 border-danger/20 text-danger mb-6 rounded-xl border p-3 text-center text-sm"
        >
          <p>{error}</p>
          {needsVerification && (
            <button
              type="button"
              onClick={handleResendVerification}
              disabled={resendState !== 'idle'}
              className="text-danger mt-2 font-medium underline underline-offset-2 disabled:opacity-60"
            >
              {resendState === 'sent'
                ? 'Enlace reenviado, revisa tu correo'
                : resendState === 'sending'
                  ? 'Enviando...'
                  : 'Reenviar correo de verificación'}
            </button>
          )}
        </div>
      )}

      {/* Formulario */}
      <form onSubmit={handleLogin} className="space-y-5" noValidate>
        <Input
          ref={emailRef}
          label="Correo Electrónico"
          type="email"
          autoComplete="email"
          required
          error={fieldErrors.email}
          className="bg-background py-3"
          placeholder="juan@ejemplo.com"
        />

        <div className="space-y-1.5">
          <Input
            ref={passwordRef}
            label="Contraseña"
            type="password"
            autoComplete="current-password"
            required
            error={fieldErrors.password}
            className="bg-background py-3"
            placeholder="••••••••"
          />
          {EMAIL_FLOWS_ENABLED && (
            <div className="text-right">
              <Link
                href="/forgot-password"
                className="text-primary hover:text-primary-dark text-xs font-medium transition-colors"
              >
                ¿Olvidaste tu contraseña?
              </Link>
            </div>
          )}
        </div>

        <Button
          type="submit"
          variant="primary"
          size="lg"
          loading={isLoading}
          disabled={!hydrated}
          className="mt-2 w-full"
        >
          Iniciar Sesión
          {!isLoading && <ArrowRight size={16} />}
        </Button>
      </form>

      {/* Fase 20 §20.3 (P7): después de la acción principal, arriba del link cruzado. */}
      <GoogleAuthButton />

      <p className="text-text-muted mt-6 text-center text-sm">
        ¿No tienes cuenta?{' '}
        <Link
          href="/register"
          className="text-primary hover:text-primary-dark font-medium transition-colors"
        >
          Regístrate
        </Link>
      </p>
    </div>
  );
}
