'use client';

import { useRef, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Plus,
  Edit2,
  Trash2,
  ArrowUpRight,
  ArrowDownRight,
  Eye,
  EyeOff,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/lib/api';
import { getApiError } from '@/lib/utils';
import { invalidateAfterCategoryChange } from '@/lib/invalidateAfterRename';
import { queryKeys } from '@/lib/queryKeys';
import QueryErrorState from '@/components/ui/QueryErrorState';
import { useCategories } from '@/lib/hooks/useCategories';
import Input from '@/components/ui/Input';
import Select from '@/components/ui/Select';
import ModalShell from '@/components/ui/ModalShell';
import Button from '@/components/ui/Button';
import Skeleton from '@/components/ui/Skeleton';
import Link from 'next/link';
import { useConfirmStore } from '@/store/useConfirmStore';
import CategoryIcon from '@/components/ui/CategoryIcon';
import type { Category } from '@/types/api';

// Fase 18 §18.4: editor de categorías propias activado (CRUD backend ya existía desde antes de
// Fase 11, oculto tras este flag desde entonces).
const CUSTOM_CATEGORY_EDITING_ENABLED = true;

const categoryTypeTranslations: Record<string, string> = {
  income: 'Ingreso',
  expense: 'Gasto',
};

function CategoryCard({
  category,
  dimmed,
  isPending,
  onToggleHidden,
  onEdit,
  onDelete,
}: {
  category: Category;
  dimmed: boolean;
  isPending: boolean;
  onToggleHidden: (category: Category) => void;
  onEdit: (category: Category) => void;
  onDelete: (id: number, name: string) => void;
}) {
  const isSystemCategory = category.user_id === null;
  const isExpense = category.type === 'expense';

  return (
    <div
      className={`bg-surface border-border/70 hover:border-border group animate-fade-in relative flex h-28 flex-col justify-between rounded-2xl border p-3 transition-all duration-200 ease-out sm:h-32 sm:p-4 ${
        isPending
          ? 'pointer-events-none scale-95 opacity-0'
          : dimmed
            ? 'opacity-45 grayscale hover:opacity-75'
            : 'scale-100 opacity-100'
      }`}
    >
      <Link
        href={`/categories/${category.id}`}
        className="block flex h-full w-full cursor-pointer flex-col justify-between transition-transform duration-200 active:scale-[0.99]"
      >
        <div className="flex items-start justify-between">
          <div
            className={`bg-background border-border/60 rounded-xl border p-2 ${isExpense ? 'text-text-muted' : 'text-primary'}`}
          >
            <CategoryIcon
              icon={category.icon}
              size={18}
              fallback={isExpense ? <ArrowDownRight size={18} /> : <ArrowUpRight size={18} />}
            />
          </div>
          {dimmed && (
            <span className="border-border/60 text-text-muted rounded-full border px-2 py-0.5 text-[10px] font-medium">
              Oculta
            </span>
          )}
        </div>

        <div>
          <h3 className="text-text truncate pr-16 text-sm font-medium">{category.name}</h3>
          <p className="text-text-muted mt-0.5 text-xs">
            {categoryTypeTranslations[category.type] || category.type}
          </p>
        </div>
      </Link>

      {/* Fase 18 §18.3: ocultar/mostrar se renderiza incondicionalmente (Decisión
          Q6 — alcanza categorías de sistema y propias); editar/eliminar sigue
          reservado a categorías propias (Fase 11 §11.6, ahora activo vía 18.4). */}
      <div className="bg-surface absolute top-4 right-4 z-10 flex gap-2 rounded-lg pl-2 opacity-100 sm:opacity-0 sm:transition-opacity sm:group-focus-within:opacity-100 sm:group-hover:opacity-100">
        <button
          onClick={(e) => {
            e.preventDefault();
            e.stopPropagation();
            onToggleHidden(category);
          }}
          className="text-text-muted hover:text-text focus-visible:ring-primary/50 rounded p-1 transition-colors focus-visible:ring-2 focus-visible:outline-none active:scale-95"
          title={category.is_hidden ? 'Mostrar categoría' : 'Ocultar categoría'}
          aria-label={category.is_hidden ? 'Mostrar categoría' : 'Ocultar categoría'}
        >
          {category.is_hidden ? <EyeOff size={16} /> : <Eye size={16} />}
        </button>
        {!isSystemCategory && CUSTOM_CATEGORY_EDITING_ENABLED && (
          <>
            <button
              onClick={(e) => {
                e.preventDefault();
                e.stopPropagation();
                onEdit(category);
              }}
              className="text-text-muted hover:text-primary focus-visible:ring-primary/50 rounded p-1 transition-colors focus-visible:ring-2 focus-visible:outline-none active:scale-95"
              title="Editar categoría"
              aria-label="Editar categoría"
            >
              <Edit2 size={16} />
            </button>
            <button
              onClick={(e) => {
                e.preventDefault();
                e.stopPropagation();
                onDelete(category.id, category.name);
              }}
              className="text-text-muted hover:text-danger focus-visible:ring-primary/50 rounded p-1 transition-colors focus-visible:ring-2 focus-visible:outline-none active:scale-95"
              title="Eliminar categoría"
              aria-label="Eliminar categoría"
            >
              <Trash2 size={16} />
            </button>
          </>
        )}
      </div>
    </div>
  );
}

export default function CategoriesPage() {
  const queryClient = useQueryClient();

  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [newCategoryName, setNewCategoryName] = useState('');
  const [newCategoryType, setNewCategoryType] = useState('expense');

  const [editingCategory, setEditingCategory] = useState<Category | null>(null);
  const [editCategoryName, setEditCategoryName] = useState('');
  const [editCategoryType, setEditCategoryType] = useState('expense');
  // Fase 12 §12.8: errores por campo (no globo nativo del navegador) + foco en el primero.
  // El editor está oculto tras CUSTOM_CATEGORY_EDITING_ENABLED (Fase 11 §11.6) pero la
  // validación se agrega igual, para cuando el flag vuelva a true.
  const [createErrors, setCreateErrors] = useState<{ name?: string }>({});
  const [editErrors, setEditErrors] = useState<{ name?: string }>({});
  const createNameRef = useRef<HTMLInputElement>(null);
  const editNameRef = useRef<HTMLInputElement>(null);

  const [showHidden, setShowHidden] = useState(false);
  // Categorías en transición de ocultar/mostrar: se marcan aquí antes de disparar la
  // mutación para que la card alcance a animar su salida (fade + scale) antes de que
  // el refetch la mueva de sección.
  const [pendingIds, setPendingIds] = useState<Set<number>>(new Set());

  const { data: categories, isPending, isLoadingError: isError, refetch } = useCategories();

  const createCategoryMutation = useMutation({
    mutationFn: async (newCategory: { name: string; type: string }) => {
      const response = await api.post('categories/', newCategory);
      return response.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.categories.all() });
      toast.success('Categoría creada');
      setIsCreateModalOpen(false);
      setNewCategoryName('');
      setNewCategoryType('expense');
    },
    onError: (error: unknown) => {
      toast.error(getApiError(error));
    },
  });

  const updateCategoryMutation = useMutation({
    mutationFn: async ({ id, data }: { id: number; data: { name: string; type: string } }) => {
      const response = await api.put(`categories/${id}`, data);
      return response.data;
    },
    onSuccess: () => {
      void invalidateAfterCategoryChange(queryClient);
      toast.success('Categoría actualizada');
      setEditingCategory(null);
    },
    onError: (error: unknown) => {
      toast.error(getApiError(error));
    },
  });

  const deleteCategoryMutation = useMutation({
    mutationFn: async (id: number) => {
      const response = await api.delete(`categories/${id}`);
      return response.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.categories.all() });
      toast.success('Categoría eliminada');
    },
    onError: (error: unknown) => {
      toast.error(getApiError(error));
    },
  });

  // Fase 18 §18.3: ocultar/mostrar "para mí" (POST crea la fila marcadora, DELETE la quita —
  // mismo patrón que push_subscriptions). No depende del form; solo invalida la query.
  const toggleHiddenMutation = useMutation({
    mutationFn: async (category: Category) => {
      if (category.is_hidden) {
        await api.delete(`categories/${category.id}/hide`);
      } else {
        await api.post(`categories/${category.id}/hide`);
      }
    },
    onSuccess: (_data, category) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.categories.all() });
      setPendingIds((prev) => {
        const next = new Set(prev);
        next.delete(category.id);
        return next;
      });
      toast.success(category.is_hidden ? 'Categoría visible' : 'Categoría ocultada');
    },
    onError: (error: unknown, category) => {
      setPendingIds((prev) => {
        const next = new Set(prev);
        next.delete(category.id);
        return next;
      });
      toast.error(getApiError(error));
    },
  });

  const handleToggleHidden = (category: Category) => {
    setPendingIds((prev) => new Set(prev).add(category.id));
    window.setTimeout(() => {
      toggleHiddenMutation.mutate(category);
    }, 200);
  };

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();

    const errors: typeof createErrors = {};
    if (!newCategoryName.trim()) errors.name = 'Ingresa un nombre para la categoría.';
    setCreateErrors(errors);
    if (errors.name) return createNameRef.current?.focus();

    createCategoryMutation.mutate({ name: newCategoryName, type: newCategoryType });
  };

  const handleUpdate = (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingCategory) return;

    const errors: typeof editErrors = {};
    if (!editCategoryName.trim()) errors.name = 'Ingresa un nombre para la categoría.';
    setEditErrors(errors);
    if (errors.name) return editNameRef.current?.focus();

    updateCategoryMutation.mutate({
      id: editingCategory.id,
      data: { name: editCategoryName, type: editCategoryType },
    });
  };

  const handleDelete = (id: number, name: string) => {
    useConfirmStore
      .getState()
      .confirm(`¿Estás seguro de que deseas eliminar la categoría "${name}"?`, () =>
        deleteCategoryMutation.mutate(id)
      );
  };

  const openEditModal = (category: Category) => {
    setEditCategoryName(category.name);
    setEditCategoryType(category.type);
    setEditErrors({});
    setEditingCategory(category);
  };

  if (isError && !categories) {
    return (
      <QueryErrorState
        message="No se pudieron cargar tus categorías. Intenta de nuevo más tarde."
        onRetry={() => refetch()}
        className="col-span-full"
      />
    );
  }
  if (isPending)
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <Skeleton key={i} className="h-28 rounded-2xl" />
        ))}
      </div>
    );

  const hiddenCategories = categories?.filter((category) => category.is_hidden) ?? [];

  return (
    <div className="relative space-y-6">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h1 className="text-text font-sans text-xl font-bold sm:text-2xl">Tus Categorías</h1>
          <p className="text-text-muted text-xs sm:text-sm">
            Organiza y clasifica tus movimientos.
          </p>
        </div>
        {CUSTOM_CATEGORY_EDITING_ENABLED && (
          <Button
            variant="primary"
            onClick={() => {
              setIsCreateModalOpen(true);
              setCreateErrors({});
            }}
            className="shrink-0"
          >
            <Plus size={18} />
            <span className="hidden sm:inline">Nueva Categoría</span>
            <span className="sm:hidden">Nueva</span>
          </Button>
        )}
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
        {categories
          ?.filter((category) => !category.is_hidden)
          .map((category) => (
            <CategoryCard
              key={category.id}
              category={category}
              dimmed={false}
              isPending={pendingIds.has(category.id)}
              onToggleHidden={handleToggleHidden}
              onEdit={openEditModal}
              onDelete={handleDelete}
            />
          ))}
      </div>

      {hiddenCategories.length > 0 && (
        <div className="space-y-4">
          <button
            type="button"
            onClick={() => setShowHidden((prev) => !prev)}
            className="text-text-muted hover:text-text flex items-center gap-1.5 text-sm font-medium transition-colors"
          >
            {showHidden ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
            {showHidden
              ? 'Ocultar categorías ocultas'
              : `Mostrar categorías ocultas (${hiddenCategories.length})`}
          </button>

          {showHidden && (
            <div className="animate-fade-in grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
              {hiddenCategories.map((category) => (
                <CategoryCard
                  key={category.id}
                  category={category}
                  dimmed={true}
                  isPending={pendingIds.has(category.id)}
                  onToggleHidden={handleToggleHidden}
                  onEdit={openEditModal}
                  onDelete={handleDelete}
                />
              ))}
            </div>
          )}
        </div>
      )}

      {CUSTOM_CATEGORY_EDITING_ENABLED && (
        <ModalShell
          isOpen={isCreateModalOpen}
          onClose={() => setIsCreateModalOpen(false)}
          title="Nueva Categoría"
        >
          <form onSubmit={handleCreate} className="space-y-4" noValidate>
            <Input
              ref={createNameRef}
              label="Nombre"
              required
              value={newCategoryName}
              onChange={(e) => setNewCategoryName(e.target.value)}
              error={createErrors.name}
              className="bg-background"
              placeholder="Ej. Suscripciones"
            />

            <Select
              label="Naturaleza"
              value={newCategoryType}
              onChange={(e) => setNewCategoryType(e.target.value)}
              className="bg-background"
            >
              <option value="expense">Gasto</option>
              <option value="income">Ingreso</option>
            </Select>

            <div className="mt-6 flex gap-3">
              <Button
                type="button"
                variant="ghost"
                onClick={() => setIsCreateModalOpen(false)}
                className="flex-1"
              >
                Cancelar
              </Button>
              <Button
                type="submit"
                variant="primary"
                loading={createCategoryMutation.isPending}
                className="flex-1"
              >
                Guardar
              </Button>
            </div>
          </form>
        </ModalShell>
      )}

      {CUSTOM_CATEGORY_EDITING_ENABLED && (
        <ModalShell
          isOpen={!!editingCategory}
          onClose={() => setEditingCategory(null)}
          title="Editar Categoría"
        >
          {editingCategory && (
            <form onSubmit={handleUpdate} className="space-y-4" noValidate>
              <Input
                ref={editNameRef}
                label="Nombre"
                required
                value={editCategoryName}
                onChange={(e) => setEditCategoryName(e.target.value)}
                error={editErrors.name}
                className="bg-background"
              />

              <Select
                label="Naturaleza"
                value={editCategoryType}
                onChange={(e) => setEditCategoryType(e.target.value)}
                className="bg-background"
              >
                <option value="expense">Gasto</option>
                <option value="income">Ingreso</option>
              </Select>

              <div className="mt-6 flex gap-3">
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => setEditingCategory(null)}
                  className="flex-1"
                >
                  Cancelar
                </Button>
                <Button
                  type="submit"
                  variant="primary"
                  loading={updateCategoryMutation.isPending}
                  className="flex-1"
                >
                  Actualizar
                </Button>
              </div>
            </form>
          )}
        </ModalShell>
      )}
    </div>
  );
}
