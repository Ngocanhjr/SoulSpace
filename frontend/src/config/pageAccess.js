export const MODEL_MANAGEMENT_PATH = "/admin/topic-classification";

export function getPageAccess(auth, isGuest, pathname) {
    if (!auth.ready) return "pending";
    if (auth.error) return "error";
    if (auth.user) {
        if (pathname.toLowerCase().replace(/\/+$/, "") === MODEL_MANAGEMENT_PATH && auth.user.role !== "ADMIN") return "forbidden";
        return "content";
    }
    const isHome = pathname === "/" || pathname === "/home";
    return isGuest && isHome ? "content" : "prompt";
}
