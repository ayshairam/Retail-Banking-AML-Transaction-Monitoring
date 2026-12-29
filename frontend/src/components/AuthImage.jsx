/* Loads an image from an authenticated API route (img tags cannot send the Bearer token). */
import { useEffect, useState } from "react";
import api from "../api/client";
import { Skeleton } from "./ui";

export default function AuthImage({ src, alt, className }) {
  const [url, setUrl] = useState(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let href;
    let alive = true;
    api.get(src, { responseType: "blob" })
      .then((r) => { href = URL.createObjectURL(r.data); if (alive) setUrl(href); })
      .catch(() => alive && setFailed(true));
    return () => { alive = false; if (href) URL.revokeObjectURL(href); };
  }, [src]);
  if (failed) return <div className="rounded-lg bg-canvas p-6 text-center text-[12.5px] text-muted">Figure not available. Run <code>python -m ml.run_pipeline</code>.</div>;
  if (!url) return <Skeleton className="h-56" />;
  return <img src={url} alt={alt} className={className} loading="lazy" />;
}
