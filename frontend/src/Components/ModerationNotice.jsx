import { useState } from "react";
import { ShieldAlert } from "lucide-react";
import { toast } from "sonner";
import { api, apiErrorMessage } from "../config/api";

export default function ModerationNotice({
  targetLabel = "Nội dung",
  moderationStatus,
  moderationReason,
  moderationCaseId,
  appealStatus,
  reviewNote,
  compact = false,
  onAppealed,
}) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [localStatus, setLocalStatus] = useState(appealStatus);

  if (moderationStatus !== "HIDDEN") return null;
  const effectiveStatus = localStatus || appealStatus || "AUTO_HIDDEN";

  const submitAppeal = async (event) => {
    event.preventDefault();
    const trimmed = reason.trim();
    if (!trimmed || submitting || !moderationCaseId) return;
    setSubmitting(true);
    try {
      await api.post("/api/v1/moderation/appeals", {
        caseId: moderationCaseId,
        reason: trimmed,
      });
      setLocalStatus("APPEALED");
      setOpen(false);
      setReason("");
      toast.success("Đã gửi khiếu nại. Quản trị viên sẽ xem xét lại nội dung của bạn.");
      onAppealed?.();
    } catch (error) {
      toast.error(apiErrorMessage(error, "Không thể gửi khiếu nại. Vui lòng thử lại."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      role="alert"
      style={{
        marginTop: compact ? 8 : 12,
        marginBottom: compact ? 4 : 12,
        padding: compact ? "10px 12px" : "12px 14px",
        borderRadius: 10,
        border: "1px solid #f0c38e",
        background: "#fff8ee",
        color: "#6b3e11",
        fontSize: compact ? 12.5 : 13.5,
        display: "grid",
        gap: 6,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 600 }}>
        <ShieldAlert size={16} style={{ flexShrink: 0, color: "#b45309" }} />
        <span>{targetLabel} này đã bị tạm ẩn với người khác</span>
      </div>
      <p style={{ margin: 0, lineHeight: 1.45 }}>
        {moderationReason ||
          "Hệ thống phát hiện nội dung có chứa ngôn từ xúc phạm hoặc gây thù địch không phù hợp tiêu chuẩn cộng đồng."}
      </p>

      {effectiveStatus === "APPEALED" && (
        <p style={{ margin: 0, fontWeight: 600, color: "#92400e" }}>
          Đã gửi khiếu nại · Đang chờ quản trị viên xem xét lại.
        </p>
      )}

      {effectiveStatus === "CONFIRMED_HIDDEN" && (
        <p style={{ margin: 0, fontWeight: 600, color: "#991b1b" }}>
          Quản trị viên đã xác nhận vi phạm tiêu chuẩn cộng đồng.
          {reviewNote ? ` Ghi chú: ${reviewNote}` : ""}
        </p>
      )}

      {effectiveStatus === "AUTO_HIDDEN" && moderationCaseId && !open && (
        <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap", marginTop: 2 }}>
          <button
            type="button"
            onClick={() => setOpen(true)}
            style={{
              padding: "5px 12px",
              borderRadius: 7,
              border: "1px solid #b45309",
              background: "#b45309",
              color: "#fff",
              fontWeight: 600,
              fontSize: 12.5,
              cursor: "pointer",
            }}
          >
            Gửi khiếu nại (Nếu nhầm lẫn)
          </button>
          <span style={{ fontSize: 12, opacity: 0.85 }}>
            Bạn không thể chỉnh sửa nội dung đang bị ẩn, nhưng có thể khiếu nại hoặc xóa.
          </span>
        </div>
      )}

      {open && (
        <form onSubmit={submitAppeal} style={{ display: "grid", gap: 8, marginTop: 4 }}>
          <textarea
            rows={2}
            maxLength={1000}
            required
            disabled={submitting}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Giải thích ngắn gọn vì sao bạn cho rằng nội dung này không vi phạm…"
            style={{
              width: "100%",
              padding: "8px 10px",
              borderRadius: 8,
              border: "1px solid #d6b084",
              background: "#fff",
              color: "#1f2937",
              fontSize: 13,
            }}
          />
          <div style={{ display: "flex", gap: 8 }}>
            <button
              type="submit"
              disabled={submitting || !reason.trim()}
              style={{
                padding: "5px 12px",
                borderRadius: 7,
                border: 0,
                background: "#0f766e",
                color: "#fff",
                fontWeight: 600,
                fontSize: 12.5,
                cursor: "pointer",
              }}
            >
              {submitting ? "Đang gửi…" : "Xác nhận gửi khiếu nại"}
            </button>
            <button
              type="button"
              disabled={submitting}
              onClick={() => setOpen(false)}
              style={{
                padding: "5px 12px",
                borderRadius: 7,
                border: "1px solid #d6b084",
                background: "#fff",
                color: "#6b3e11",
                fontSize: 12.5,
                cursor: "pointer",
              }}
            >
              Hủy
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
