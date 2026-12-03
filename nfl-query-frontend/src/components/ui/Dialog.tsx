import { useEffect, useRef, type ReactNode } from 'react';

import { cn } from '@/lib/cn';
import { Icon } from './Icon';

interface DialogProps {
  open: boolean;
  title: string;
  onClose: () => void;
  children: ReactNode;
  placement?: 'center' | 'left';
}

const PLACEMENT = {
  center: 'm-auto w-[min(26rem,calc(100vw-2rem))] rounded-2xl',
  left: 'my-0 mr-auto ml-0 h-dvh max-h-dvh w-[min(20rem,85vw)] overflow-y-auto rounded-r-2xl',
};

// Native <dialog>: focus trapping, Escape to close and the backdrop come from the browser.
export function Dialog({ open, title, onClose, children, placement = 'center' }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal?.();
    if (!open && dialog.open) dialog.close?.();
  }, [open]);

  return (
    <dialog
      ref={ref}
      aria-label={title}
      onClose={onClose}
      onClick={(event) => event.target === ref.current && onClose()}
      className={cn('border border-border bg-surface p-0 text-text shadow-xl', PLACEMENT[placement])}
    >
      {open && (
        <div className="p-6">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-lg font-semibold">{title}</h2>
            <button type="button" onClick={onClose} aria-label="Close" className="rounded-md p-1 text-muted hover:text-text">
              <Icon name="close" />
            </button>
          </div>
          {children}
        </div>
      )}
    </dialog>
  );
}
