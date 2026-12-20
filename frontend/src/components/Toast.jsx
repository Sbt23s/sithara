import { createContext, useCallback, useContext, useMemo, useState } from "react";

const ToastContext = createContext(null);

// Small pop-up messages ("Saved", "Something failed") that disappear by themselves
export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const push = useCallback((tone, text) => {
    const id = Date.now() + Math.random();
    setItems((x) => [...x, { id, tone, text }]);
    setTimeout(() => setItems((x) => x.filter((i) => i.id !== id)), 4500);
  }, []);
  const toast = useMemo(() => ({ success: (t) => push("green", t), error: (t) => push("red", t) }), [push]);
  return (
    <ToastContext.Provider value={toast}>
      {children}
      <div className="toasts" aria-live="polite">
        {items.map((i) => <div key={i.id} className={`toast toast-${i.tone}`}>{i.text}</div>)}
      </div>
    </ToastContext.Provider>
  );
}

export const useToast = () => useContext(ToastContext);
