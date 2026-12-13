import {useCallback, useEffect, useRef, useState} from "react";
import {Bell, ShieldAlert} from "lucide-react";
import {useNavigate} from "react-router-dom";
import {api, apiErrorMessage} from "../../config/api";
import Timestamp from "../Timestamp";
import { Skeleton } from "../Skeleton";
import {
    DropdownMenu,
    DropdownMenuContent,
    DropdownMenuItem,
    DropdownMenuLabel,
    DropdownMenuSeparator,
    DropdownMenuTrigger,
} from "../ui/dropdown-menu";
import style from "./Navigation.module.css";

const ENDPOINT = "/api/v1/notifications";
const BADGE_LIMIT = 99;
const HOVER_CLOSE_DELAY_MS = 250;
const EMPTY_PAGE = {items: [], nextCursor: null, unreadCount: 0};
const MESSAGES = {
    BLOG_LIKE: "liked your post.",
    COMMENT_LIKE: "liked your comment.",
    BLOG_SHARE: "reposted your post.",
    BLOG_COMMENT: "commented on your post.",
    COMMENT_REPLY: "replied to your comment.",
    CONTENT_HIDDEN: "đã tạm ẩn nội dung của bạn do vi phạm tiêu chuẩn cộng đồng.",
    APPEAL_APPROVED: "đã khôi phục nội dung sau khi xem xét khiếu nại.",
    APPEAL_REJECTED: "đã xem xét khiếu nại và giữ ẩn nội dung.",
};
const MODERATION_TYPES = new Set(["CONTENT_HIDDEN", "APPEAL_APPROVED", "APPEAL_REJECTED"]);

export default function Notifications() {
    const [open, setOpen] = useState(false);
    const [page, setPage] = useState(EMPTY_PAGE);
    const [loading, setLoading] = useState(false);
    const [marking, setMarking] = useState(false);
    const [error, setError] = useState("");
    const request = useRef(null);
    const hoverOpened = useRef(false);
    const closeTimer = useRef(null);
    const navigate = useNavigate();

    const load = useCallback(async (cursor, preservePage = false) => {
        request.current?.abort();
        const controller = new AbortController();
        request.current = controller;
        setLoading(true);
        setError("");
        try {
            const {data} = await api.get(ENDPOINT, {
                params: cursor ? {cursor} : undefined,
                signal: controller.signal,
            });
            if (controller.signal.aborted) return;
            setPage((current) => cursor ? {...data, items: [...current.items, ...data.items]} : data);
        } catch (failure) {
            if (controller.signal.aborted) return;
            if (!cursor && !preservePage) setPage(EMPTY_PAGE);
            setError(apiErrorMessage(failure, "Unable to load notifications."));
        } finally {
            if (!controller.signal.aborted) {
                request.current = null;
                setLoading(false);
            }
        }
    }, []);

    useEffect(() => {
        load();
        return () => {
            request.current?.abort();
            clearTimeout(closeTimer.current);
        };
    }, [load]);

    const changeOpen = (next, fromHover = false) => {
        clearTimeout(closeTimer.current);
        if (next) {
            hoverOpened.current = fromHover;
            if (!open && !marking) load();
        }
        setOpen(next);
    };

    const closeOnLeave = (event) => {
        if (event.pointerType === "mouse" && hoverOpened.current) {
            closeTimer.current = setTimeout(() => setOpen(false), HOVER_CLOSE_DELAY_MS);
        }
    };

    const keepFocusOnHover = (event) => {
        if (hoverOpened.current) event.preventDefault();
    };

    const select = async (event, item) => {
        event.preventDefault();
        if (request.current) return;
        const controller = new AbortController();
        request.current = controller;
        setMarking(true);
        setError("");
        try {
            const {data} = await api.patch(`${ENDPOINT}/${item.id}/read`, undefined, {signal: controller.signal});
            if (controller.signal.aborted) return;
            setPage((current) => ({
                ...current,
                items: current.items.map((row) => row.id === item.id ? {...row, readAt: data.readAt} : row),
                unreadCount: item.readAt ? current.unreadCount : Math.max(0, current.unreadCount - 1),
            }));
            changeOpen(false);
            navigate(`/post/${item.blogId}${item.commentId ? `?comment=${item.commentId}` : ""}`);
        } catch (failure) {
            if (!controller.signal.aborted) setError(apiErrorMessage(failure, "Unable to open this notification."));
        } finally {
            if (!controller.signal.aborted) {
                request.current = null;
                setMarking(false);
            }
        }
    };

    const markAll = async (event) => {
        event.preventDefault();
        if (request.current || !page.unreadCount) return;
        const controller = new AbortController();
        request.current = controller;
        setMarking(true);
        setError("");
        try {
            await api.patch(`${ENDPOINT}/read-all`, undefined, {signal: controller.signal});
            if (controller.signal.aborted) return;
            request.current = null;
            await load(undefined, true);
        } catch (failure) {
            if (!controller.signal.aborted) setError(apiErrorMessage(failure, "Unable to mark notifications as read."));
        } finally {
            if (!controller.signal.aborted) {
                if (request.current === controller) request.current = null;
                setMarking(false);
            }
        }
    };

    const {items, nextCursor, unreadCount} = page;
    const busy = loading || marking;
    const badge = unreadCount > 0 && (
        <span className={style.notificationBadge} aria-hidden="true">
      {unreadCount > BADGE_LIMIT ? `${BADGE_LIMIT}+` : unreadCount}
    </span>
    );

    return (
        <DropdownMenu modal={false} open={open} onOpenChange={changeOpen}>
            <DropdownMenuTrigger asChild>
                <button
                    type="button"
                    className={style.notificationTrigger}
                    aria-label={unreadCount ? `Notifications (${unreadCount} unread)` : "Notifications"}
                    onPointerEnter={(event) => {
                        if (event.pointerType !== "mouse") return;
                        if (open) clearTimeout(closeTimer.current);
                        else changeOpen(true, true);
                    }}
                    onPointerLeave={closeOnLeave}
                >
          <span className={style.notificationTab} aria-hidden="true">
            <Bell size={22}/>
              {badge}
          </span>
                </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" sideOffset={0} collisionPadding={{top: 8, bottom: 8, left: 8, right: 0}}
                                 onPointerEnter={() => clearTimeout(closeTimer.current)}
                                 onPointerLeave={closeOnLeave}
                                 onOpenAutoFocus={keepFocusOnHover}
                                 onCloseAutoFocus={keepFocusOnHover}
                                 className={`${style.notificationPanel} overflow-visible border-0 bg-transparent p-0 shadow-none`}>
                <div className={`${style.notificationPanelBody} bg-popover p-2 shadow-md`}>
                    <div className="flex items-center gap-2 px-2 py-1">
                        <DropdownMenuItem asChild
                                          className="relative grid size-9 cursor-pointer place-items-center rounded-md p-0">
                            <button type="button" aria-label="Close notifications">
                                <Bell aria-hidden="true" className="size-5 text-current"/>
                                {badge}
                            </button>
                        </DropdownMenuItem>
                        <DropdownMenuLabel className="p-0 text-base">Notifications</DropdownMenuLabel>
                        <DropdownMenuItem
                            className="ml-auto cursor-pointer text-sm font-medium"
                            disabled={busy || !unreadCount}
                            onSelect={markAll}
                        >
                            Mark all as read
                        </DropdownMenuItem>
                    </div>
                    <DropdownMenuSeparator/>
                    {error && <p className="px-3 py-2 text-sm text-red-700" role="alert">{error}</p>}
                    {items.map((item) => {
                        const isMod = MODERATION_TYPES.has(item.type);
                        return (
                        <DropdownMenuItem key={item.id} disabled={busy} onSelect={(event) => select(event, item)}
                                          className={`my-1 cursor-pointer items-start gap-3 rounded-lg px-3 py-2.5 ${!item.readAt ? "bg-amber-50 text-stone-900 focus:bg-amber-100" : ""}`}>
              {isMod && <ShieldAlert size={18} className="mt-0.5 shrink-0 text-amber-700" aria-hidden="true" />}
              <span className="min-w-0 flex-1 wrap-break-word">
                {isMod ? (
                    <>
                        <strong className="block">{item.title || item.actor.fullname}</strong>
                        <span className="text-xs text-stone-700">{item.message || MESSAGES[item.type]}</span>
                    </>
                ) : (
                    <><strong>{item.actor.fullname}</strong> {MESSAGES[item.type]}</>
                )}
                  <Timestamp value={item.createdAt} className="mt-1 block text-xs text-stone-600"/>
              </span>
                            {!item.readAt &&
                                <span className="mt-1.5 size-2 shrink-0 rounded-full bg-amber-700" role="img"
                                      aria-label="Unread"/>}
                        </DropdownMenuItem>
                        );
                    })}
                    {loading && !items.length && (
                        <Skeleton kind="notifications" label="Loading notifications" className="grid gap-2 px-3 py-2">
                            <span className="skeleton-block h-3 w-4/5" aria-hidden="true"/>
                            <span className="skeleton-block h-2.5 w-2/5" aria-hidden="true"/>
                        </Skeleton>
                    )}
                    {!items.length && !busy && !error && <p className="px-3 py-2 text-sm">No notifications yet.</p>}
                    {nextCursor && (
                        <DropdownMenuItem className="justify-center font-medium" disabled={busy} onSelect={(event) => {
                            event.preventDefault();
                            load(nextCursor);
                        }}>Load more</DropdownMenuItem>
                    )}
                    {error && !items.length && (
                        <DropdownMenuItem className="justify-center font-medium" onSelect={(event) => {
                            event.preventDefault();
                            load();
                        }}>Try again</DropdownMenuItem>
                    )}
                </div>
            </DropdownMenuContent>
        </DropdownMenu>
    );
}
