"use client";
import { createContext, useCallback, useContext, useRef, useState } from "react";

type Toast = { id: number; message: string };
const ToastContext = createContext<{ show: (message: string) => void }>({ show: () => {} });

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const nextId = useRef(0);

  const show = useCallback((message: string) => {
    const id = nextId.current++;
    setToasts((t) => [...t, { id, message }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 3200);
  }, []);

  return (
    <ToastContext.Provider value={{ show }}>
      {children}
      <div className="fixed top-4 left-1/2 -translate-x-1/2 z-[100] flex flex-col gap-2 items-center px-4 w-full max-w-md">
        {toasts.map((t) => (
          <div
            key={t.id}
            className="bg-ink-950 text-white border border-ink-700 rounded-xl px-4 py-3 text-sm shadow-glow flex items-center gap-2 w-full animate-toast-in"
          >
            <span className="text-emerald-400">✓</span>
            <span>{t.message}</span>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext).show;
}
