'use client';

import { useEffect, useCallback } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useUiStore } from '@/store/useUiStore';
import { useCurrentUser } from '@/lib/hooks/useCurrentUser';
import { useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { forgetDevice } from '@/lib/deviceMemory';
import {
  LayoutDashboard,
  TrendingUp,
  Wallet,
  ArrowLeftRight,
  PieChart,
  Mail,
  Repeat,
  Landmark,
  Tags,
  Settings,
  ChevronLeft,
  ChevronRight,
  LogOut,
  X,
} from 'lucide-react';
import ThemeToggle from '@/components/ThemeToggle';
import NotificationBell from '@/components/NotificationBell';

export default function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const { isSidebarOpen, toggleSidebar, closeSidebar } = useUiStore();
  const { data: user } = useCurrentUser();
  const queryClient = useQueryClient();
  // D50-17: sin decidir se pinta como en escritorio (abierto) y, en móvil, fuera de pantalla.
  const expanded = isSidebarOpen !== false;
  const openOnMobile = isSidebarOpen === true;

  const isMobile = useCallback(() => {
    if (typeof window === 'undefined') return false;
    return window.innerWidth < 640;
  }, []);

  useEffect(() => {
    if (isMobile()) closeSidebar();
  }, [pathname, closeSidebar, isMobile]);

  useEffect(() => {
    const handleResize = () => {
      if (!isMobile()) closeSidebar();
    };
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, [closeSidebar, isMobile]);

  const handleLogout = async () => {
    // Fase 26 (Decisión F4): sin body — el cookie refresh_token (HttpOnly) viaja solo
    // con withCredentials; el backend limpia los cookies en su propia respuesta.
    try {
      await api.post('auth/logout');
    } catch {
      // Si falla la revocación, el token expirará solo
    }
    queryClient.clear();
    forgetDevice();
    router.push('/login');
  };

  const primaryNavItems = [
    { name: 'Dashboard', href: '/', icon: LayoutDashboard },
    { name: 'Transacciones', href: '/transactions', icon: ArrowLeftRight },
    { name: 'Presupuestos', href: '/budgets', icon: PieChart },
    { name: 'Sobres', href: '/funds', icon: Mail },
    { name: 'Recurrentes', href: '/recurring', icon: Repeat },
    { name: 'CDT', href: '/cdts', icon: Landmark },
  ];

  const secondaryNavItems = [
    { name: 'Analítica', href: '/analytics', icon: TrendingUp },
    { name: 'Cuentas', href: '/accounts', icon: Wallet },
    { name: 'Categorías', href: '/categories', icon: Tags },
    // Fase 14 §14.6.2: página de configuración infrecuente, no parte del flujo diario —
    // vive en el bloque secundario junto a la analítica/cuentas/categorías.
    { name: 'Ajustes', href: '/settings', icon: Settings },
  ];

  const renderNavItem = (item: (typeof primaryNavItems)[number]) => {
    const Icon = item.icon;
    const isActive = pathname === item.href;

    return (
      <Link
        key={item.href}
        href={item.href}
        onClick={() => {
          if (isMobile()) closeSidebar();
        }}
        className={`group relative flex items-center rounded-xl text-sm font-medium transition-colors duration-200 ${
          expanded ? 'space-x-3 px-4 py-3' : 'mx-auto h-12 w-12 justify-center'
        } ${
          isActive
            ? 'bg-primary text-background shadow-primary/10 font-semibold shadow-lg active:brightness-95'
            : 'text-text-muted hover:text-text hover:bg-surface-elevated active:bg-surface'
        }`}
      >
        <Icon
          size={22}
          className={
            isActive
              ? 'text-background'
              : 'text-text-muted group-hover:text-primary transition-colors'
          }
        />
        <span
          className={`transition-opacity duration-200 ${expanded ? 'opacity-100' : 'hidden opacity-0'}`}
        >
          {item.name}
        </span>

        {/* Tooltip flotante si el sidebar está colapsado */}
        {!expanded && (
          <div className="bg-surface-elevated text-text border-border shadow-background/40 absolute left-24 z-50 origin-left scale-0 rounded-md border px-2.5 py-1.5 font-sans text-xs shadow-xl transition-[transform,opacity] duration-150 group-hover:scale-100">
            {item.name}
          </div>
        )}
      </Link>
    );
  };

  return (
    <>
      {/* Backdrop móvil */}
      <div
        className={`bg-background/50 fixed inset-0 z-30 backdrop-blur-sm transition-opacity duration-300 sm:hidden ${
          openOnMobile ? 'opacity-100' : 'pointer-events-none opacity-0'
        }`}
        onClick={closeSidebar}
      />

      <aside
        className={`bg-surface border-border/70 fixed top-0 left-0 z-40 flex h-screen flex-col justify-between border-r transition-[width] duration-300 ease-in-out ${
          expanded ? 'w-64' : 'w-20'
        } ${openOnMobile ? 'max-sm:translate-x-0' : 'max-sm:-translate-x-full'}`}
      >
        {/* Parte Superior: Logo / Nombre */}
        <div>
          <div className="border-border/40 flex h-20 items-center justify-between border-b px-6">
            <span
              className={`text-primary font-semibold tracking-wider transition-opacity duration-200 ${expanded ? 'opacity-100' : 'hidden opacity-0'}`}
            >
              OIKOS .
            </span>
            <button
              onClick={toggleSidebar}
              className="bg-background hover:bg-surface-elevated border-border/70 text-text-muted hover:text-text cursor-pointer rounded-lg border p-1.5 transition-colors active:scale-95"
              aria-label={expanded ? 'Cerrar menú' : 'Abrir menú'}
              aria-expanded={expanded}
            >
              {expanded && (
                <span className="sm:hidden">
                  <X size={16} />
                </span>
              )}
              <span className="hidden sm:block">
                {expanded ? <ChevronLeft size={16} /> : <ChevronRight size={16} />}
              </span>
            </button>
          </div>

          {/* Navegación Principal */}
          <nav className="mt-6 space-y-1.5 px-3">{primaryNavItems.map(renderNavItem)}</nav>
          <div
            className={`border-border/40 mx-3 my-3 border-t ${expanded ? '' : 'mx-4'}`}
            role="separator"
          />
          <nav className="space-y-1.5 px-3">{secondaryNavItems.map(renderNavItem)}</nav>
        </div>

        {/* Parte Inferior: Perfil / Cerrar Sesión */}
        <div className="border-border/40 border-t p-3">
          {expanded ? (
            <>
              <div className="bg-background/40 border-border/40 flex items-center justify-between gap-2 rounded-xl border p-2 px-3">
                <div className="flex min-w-0 items-center space-x-3">
                  <div className="bg-surface-elevated border-border text-primary flex h-8 w-8 shrink-0 items-center justify-center rounded-full border text-xs font-semibold uppercase">
                    {user?.full_name
                      ?.split(' ')
                      .map((n: string) => n[0])
                      .join('') || 'U'}
                  </div>
                  <div className="flex min-w-0 flex-col">
                    <span className="text-text truncate text-xs font-medium">
                      {user?.full_name || 'Usuario'}
                    </span>
                    <span className="text-text-muted truncate text-[10px]">
                      {user?.email || ''}
                    </span>
                  </div>
                </div>
                <div className="flex shrink-0 items-center gap-1">
                  <NotificationBell />
                  <ThemeToggle />
                  <button
                    onClick={handleLogout}
                    className="text-text-muted hover:text-danger cursor-pointer rounded-lg p-1.5 transition-colors active:scale-95"
                    title="Cerrar sesión"
                    aria-label="Cerrar sesión"
                  >
                    <LogOut size={16} />
                  </button>
                </div>
              </div>
              {/* Enlaces legales (Fase 12 §12.10): se ocultan con el sidebar colapsado, sin
                  tooltip propio — no son wayfinding primario. */}
              <div className="text-text-muted mt-2 flex items-center justify-between px-1 text-[11px]">
                <Link href="/legal/privacidad" className="hover:text-text transition-colors">
                  Privacidad
                </Link>
                <Link href="/legal/terminos" className="hover:text-text transition-colors">
                  Términos
                </Link>
              </div>
            </>
          ) : (
            <div className="flex flex-col items-center gap-3">
              <div className="bg-surface-elevated border-border text-primary flex h-8 w-8 items-center justify-center rounded-full border text-xs font-semibold uppercase">
                {user?.full_name
                  ?.split(' ')
                  .map((n: string) => n[0])
                  .join('') || 'U'}
              </div>
              <NotificationBell />
              <ThemeToggle />
              <button
                onClick={handleLogout}
                className="text-text-muted hover:text-danger cursor-pointer rounded-lg p-1.5 transition-colors active:scale-95"
                title="Cerrar sesión"
                aria-label="Cerrar sesión"
              >
                <LogOut size={16} />
              </button>
            </div>
          )}
        </div>
      </aside>
    </>
  );
}
