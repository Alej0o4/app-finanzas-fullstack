import { useEffect, useRef } from 'react';

/** Marca de la entrada extra del historial. Hay una sola mientras haya algún diálogo abierto. */
const MARK = '__oikosDialog';

/** Diálogos abiertos, el de arriba al final. */
const openDialogs: { close: () => void }[] = [];
let goingBack = false;
let scheduled = false;

const onMarkedEntry = () => Boolean(window.history.state?.[MARK]);

/** Deja el historial como piden los diálogos abiertos: con la entrada extra si hay alguno, sin ella si no. */
function sync() {
  scheduled = false;
  if (goingBack) return; // se repite al llegar el `popstate`
  if (openDialogs.length > 0 && !onMarkedEntry()) {
    // Next conserva en `history.state` lo suyo y agrega esto; sin URL, la página no cambia.
    window.history.pushState({ [MARK]: true }, '');
  } else if (openDialogs.length === 0 && onMarkedEntry()) {
    goingBack = true;
    window.history.back();
  }
}

/** Aplazado: cerrar un diálogo y abrir otro en el mismo turno no toca el historial. */
function scheduleSync() {
  if (scheduled) return;
  scheduled = true;
  setTimeout(sync);
}

function handlePopState() {
  if (goingBack) goingBack = false;
  else if (!onMarkedEntry()) openDialogs.at(-1)?.close();
  // Puede quedar uno debajo, o el diálogo no haberse dejado cerrar (guardado en curso).
  scheduleSync();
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
}
