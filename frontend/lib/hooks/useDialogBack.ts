import { useEffect, useRef } from 'react';
import { usePathname } from 'next/navigation';

/** Marca de las entradas extra del historial: cuántos diálogos hay abiertos en esa entrada. */
const MARK = '__oikosDialog';

/** Diálogos abiertos, el de arriba al final. */
const openDialogs: { close: () => void }[] = [];
let goingBack: ReturnType<typeof setTimeout> | null = null;
let scheduled = false;

const depth = () => Number(window.history.state?.[MARK] ?? 0);

/** Una entrada extra por diálogo abierto. Se apila al abrirlo, con el gesto del usuario: Chrome salta en el
 *  botón atrás las que se apilan sin interacción, así que no sirve reponerlas al volver. */
function sync() {
  scheduled = false;
  if (typeof window === 'undefined') return; // en los tests, el temporizador puede llegar tras cerrar jsdom
  if (goingBack) return; // se repite al terminar
  const extra = depth() - openDialogs.length;
  for (let n = extra; n < 0; n++) {
    // Next conserva en `history.state` lo suyo y agrega esto; sin URL, la página no cambia.
    window.history.pushState({ [MARK]: depth() + 1 }, '');
  }
  if (extra > 0) {
    // El `popstate` no llega si otra navegación cancela el retroceso.
    goingBack = setTimeout(finishGoingBack, 500);
    window.history.go(-extra);
  }
}

/** Aplazado: cerrar un diálogo y abrir otro en el mismo turno no toca el historial. */
function scheduleSync() {
  if (scheduled) return;
  scheduled = true;
  setTimeout(sync);
}

function finishGoingBack() {
  if (goingBack) clearTimeout(goingBack);
  goingBack = null;
  scheduleSync();
}

function handlePopState() {
  if (goingBack) return finishGoingBack();
  for (const dialog of openDialogs.slice(depth()).reverse()) dialog.close();
  scheduleSync(); // por si alguno no se dejó cerrar (guardado en curso)
}

/**
 * El botón atrás cierra el diálogo de arriba en vez de cambiar la página de fondo (QA-069).
 *
 * Si un diálogo lleva a otra página, navega con `replace` y sin cerrarse: la página nueva ocupa el lugar de la
 * entrada extra y el diálogo se desmonta con la anterior. Cerrarlo antes haría que el `back()` compitiera
 * con la navegación.
 */
export function useDialogBack(isOpen: boolean, onClose: () => void) {
  const closeRef = useRef(onClose);
  useEffect(() => {
    closeRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    if (!isOpen) return;
    const dialog = { close: () => closeRef.current() };
    if (openDialogs.length === 0) window.addEventListener('popstate', handlePopState);
    openDialogs.push(dialog);
    scheduleSync();
    return () => {
      openDialogs.splice(openDialogs.indexOf(dialog), 1);
      scheduleSync();
    };
  }, [isOpen]);

  // Los diálogos del layout siguen abiertos al cambiar de página, y la nueva se apila sin la marca.
  const pathname = usePathname();
  useEffect(() => {
    if (isOpen) scheduleSync();
  }, [isOpen, pathname]);
}
