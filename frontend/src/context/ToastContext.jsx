import { createContext, useCallback, useContext, useState } from "react";
import { CheckCircle2, AlertTriangle, Info, X } from "lucide-react";

const ToastContext = createContext(null);

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);
  const dismiss = useCallback((id) => setToasts((t) => t.filter((x) => x.id !== id)), []);
  const push = useCallback((type, message) => {
    const id = Math.random().toString(36).slice(2);
    setToasts((t) => [...t, { id, type, message }]);
    setTimeout(() => dismiss(id), type === "error" ? 7000 : 4000);
  }, [dismiss]);
  const api = { success: (m) => push("success", m), error: (m) => push("error", m), info: (m) => push("info", m) };
  const icons = { success: CheckCircle2, error: AlertTriangle, info: Info };
  const tone = { success: "border-ok/30 text-ok-700", error: "border-risk/30 text-risk-600", info: "border-line text-ink" };
  return (
    <ToastContext.Provider value={api}>
      {children}
      <div className="fixed bottom-5 right-5 z-[100] flex flex-col gap-2 w-[min(380px,calc(100vw-2.5rem))]" role="status" aria-live="polite">
        {toasts.map((t) => {
          const Icon = icons[t.type];
          return (
            <div key={t.id} className={`animate-fade-in flex items-start gap-3 rounded-xl border bg-surface px-4 py-3 shadow-lift ${tone[t.type]}`}>
              <Icon size={18} className="mt-0.5 shrink-0" />
              <p className="text-[13.5px] text-ink flex-1">{t.message}</p>
              <button onClick={() => dismiss(t.id)} className="text-muted hover:text-ink" aria-label="Dismiss"><X size={16} /></button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export const useToast = () => useContext(ToastContext);
