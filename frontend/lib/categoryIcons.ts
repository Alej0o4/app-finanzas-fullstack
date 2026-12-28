import {
  Bus,
  Car,
  CarTaxiFront,
  CircleEllipsis,
  Coins,
  Fuel,
  Gamepad2,
  Gift,
  GraduationCap,
  Heart,
  HeartHandshake,
  HeartPulse,
  House,
  Landmark,
  Radio,
  ShoppingCart,
  TrendingUp,
  Utensils,
  UtensilsCrossed,
  Wallet,
  type LucideIcon,
} from 'lucide-react';

/**
 * Íconos del catálogo del sistema (`backend/app/core/default_categories.py`), importados por
 * nombre: un `import *` de lucide mete la librería entera en el bundle. Al añadir una categoría
 * predefinida hay que añadir aquí su ícono (lo comprueba `categoryIcons.test.ts`).
 *
 * Es un `Map` y no un objeto para que un nombre como `constructor` no resuelva a algo heredado.
 */
export const categoryIcons: ReadonlyMap<string, LucideIcon> = new Map(
  Object.entries({
    Bus,
    Car,
    CarTaxiFront,
    CircleEllipsis,
    Coins,
    Fuel,
    Gamepad2,
    Gift,
    GraduationCap,
    Heart,
    HeartHandshake,
    HeartPulse,
    House,
    Landmark,
    Radio,
    ShoppingCart,
    TrendingUp,
    Utensils,
    UtensilsCrossed,
    Wallet,
  })
);
