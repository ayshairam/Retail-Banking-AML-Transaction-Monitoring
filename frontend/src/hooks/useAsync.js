import { useCallback, useEffect, useRef, useState } from "react";
import { apiError } from "../api/client";

/** Loads data with loading / error state; `reload()` re-runs. Ignores stale responses. */
export default function useAsync(fn, deps = []) {
  const [state, setState] = useState({ data: null, loading: true, error: null });
  const seq = useRef(0);
  const run = useCallback(() => {
    const id = ++seq.current;
    setState((s) => ({ ...s, loading: true, error: null }));
    return fn()
      .then((data) => { if (id === seq.current) setState({ data, loading: false, error: null }); return data; })
      .catch((e) => { if (id === seq.current) setState({ data: null, loading: false, error: apiError(e) }); });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(() => { run(); }, [run]);
  return { ...state, reload: run, setData: (data) => setState((s) => ({ ...s, data })) };
}
