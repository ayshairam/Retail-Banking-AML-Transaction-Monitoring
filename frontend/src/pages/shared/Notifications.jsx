import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bell, CheckCheck, Trash2 } from "lucide-react";
import { Badge, Button, Card, EmptyState, ErrorState, PageHeader, Pagination, Skeleton, Tabs, cx } from "../../components/ui";
import { Me } from "../../api/services";
import { apiError } from "../../api/client";
import useAsync from "../../hooks/useAsync";
import { useToast } from "../../context/ToastContext";
import { dateTime, timeAgo, titleCase } from "../../utils/format";

export default function Notifications() {
  const nav = useNavigate();
  const toast = useToast();
  const [tab, setTab] = useState("all");
  const [page, setPage] = useState(1);
  const { data, loading, error, reload } = useAsync(() => Me.notifications({ unread_only: tab === "unread", page, page_size: 15 }), [tab, page]);
  const act = async (fn, msg) => { try { await fn(); if (msg) toast.success(msg); reload(); window.dispatchEvent(new Event("sb:notifications")); } catch (e) { toast.error(apiError(e).message); } };
  const open = async (n) => { if (!n.read) await act(() => Me.markRead(n.id)); if (n.link) nav(n.link); };
  return (
    <>
      <PageHeader eyebrow="Inbox" title="Notifications" actions={<Button variant="secondary" icon={CheckCheck} disabled={!data?.unread} onClick={() => act(Me.markAllRead, "All notifications marked as read.")}>Mark all read</Button>} />
      <Card>
        <Tabs className="px-3" value={tab} onChange={(v) => { setTab(v); setPage(1); }} tabs={[{ value: "all", label: "All" }, { value: "unread", label: "Unread", count: data?.unread }]} />
        {error ? <ErrorState error={error} onRetry={reload} className="m-4" /> : loading && !data ? <Skeleton className="h-60 m-4" /> : !data.items.length ? <EmptyState icon={Bell} title={tab === "unread" ? "You're all caught up" : "No notifications yet"} /> : (
          <>
            <ul className="divide-y divide-line">
              {data.items.map((n) => (
                <li key={n.id} className={cx("flex gap-3 px-5 py-4", !n.read && "bg-brand-50/40")}>
                  <span className={cx("mt-1.5 h-2 w-2 rounded-full shrink-0", n.read ? "bg-transparent" : "bg-brand-500")} aria-label={n.read ? undefined : "Unread"} />
                  <button className="flex-1 text-left min-w-0" onClick={() => open(n)}>
                    <div className="flex flex-wrap items-center gap-2"><p className="font-medium text-[14px]">{n.title}</p><Badge>{titleCase(n.category)}</Badge></div>
                    <p className="text-[13px] text-ink/80 mt-0.5">{n.body}</p>
                    <p className="text-[12px] text-muted mt-1" title={dateTime(n.created_at)}>{timeAgo(n.created_at)}</p>
                  </button>
                  <Button size="sm" variant="ghost" icon={Trash2} aria-label="Delete notification" onClick={() => act(() => Me.deleteNotification(n.id), "Notification deleted.")} />
                </li>
              ))}
            </ul>
            <Pagination page={data.page} pages={data.pages} total={data.total} pageSize={15} onChange={setPage} />
          </>
        )}
      </Card>
    </>
  );
}
