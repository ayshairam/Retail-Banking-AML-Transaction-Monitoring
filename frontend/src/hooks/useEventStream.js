import { useEffect, useRef, useState } from "react";
import { tokenStore } from "../api/client";

const BASE = import.meta.env.VITE_API_URL || "/api";

/**
 * Server-Sent Events over fetch (so the Bearer token can be sent in a header, which EventSource can't do).
 * Reconnects with back-off. status: "connecting" | "open" | "offline".
 */
export default function useEventStream(path, onEvent, { enabled = true } = {}) {
  const [status, setStatus] = useState("connecting");
  const handler = useRef(onEvent);
  handler.current = onEvent;

  useEffect(() => {
    if (!enabled) { setStatus("offline"); return undefined; }
    let stopped = false;
    let ctrl;
    let retry = 1000;
    let timer;

    const connect = async () => {
      ctrl = new AbortController();
      setStatus("connecting");
      try {
        const res = await fetch(BASE + path, { headers: { Authorization: `Bearer ${tokenStore.get()}`, Accept: "text/event-stream" }, signal: ctrl.signal, cache: "no-store" });
        if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`);
        setStatus("open");
        retry = 1000;
        const reader = res.body.getReader();
        const dec = new TextDecoder();
        let buf = "";
        for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          buf += dec.decode(value, { stream: true });
          let i;
          while ((i = buf.indexOf("\n\n")) >= 0) {
            const chunk = buf.slice(0, i);
            buf = buf.slice(i + 2);
            let event = "message";
            const data = [];
            for (const line of chunk.split("\n")) {
              if (line.startsWith("event:")) event = line.slice(6).trim();
              else if (line.startsWith("data:")) data.push(line.slice(5).trim());
            }
            if (data.length) {
              try { handler.current?.(event, JSON.parse(data.join("\n"))); } catch { /* ignore malformed event */ }
            }
          }
        }
      } catch (e) {
        if (stopped || e.name === "AbortError") return;
      }
      if (stopped) return;
      setStatus("offline");
      timer = setTimeout(connect, retry);
      retry = Math.min(retry * 2, 30000);
    };
    connect();
    return () => { stopped = true; clearTimeout(timer); ctrl?.abort(); };
  }, [path, enabled]);

  return status;
}
