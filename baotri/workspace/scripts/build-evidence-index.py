"""Build the official evidence index from the artifacts already on disk."""

import json
from pathlib import Path
from urllib.parse import quote


EVIDENCE = Path(__file__).resolve().parents[2] / "Corrective_Maintenance"
FOLDERS = {
    "C03": "C03_Chon_anh",
    "C02": "C02_Chi_tiet_bai_viet",
    "C01": "C01_Danh_sach_bai_viet",
}
PROOFS = {
    "TC-C03-01": "Bản nháp giữ A rồi B qua hai lượt chọn.",
    "TC-C03-02": "Chấp nhận tổng cộng 10 ảnh từ hai lượt chọn.",
    "TC-C03-03": "Báo lỗi khi vượt 10 ảnh và giữ 8 ảnh đã chọn.",
    "TC-C03-04": "Từ chối lượt có tệp sai loại và giữ ảnh A đã chọn.",
    "TC-C03-05": "Multipart trình duyệt có A và B đúng bytes. Bảng tin dùng phản hồi kiểm soát.",
    "TC-C03-05-LIVE": "Multipart và chi tiết đọc lại qua Spring Boot đều có A và B, đúng bytes ảnh.",
    "TC-C03-06": "Xóa A rồi thêm lại A, giữ B và thứ tự B, A.",
    "TC-C02-01": "HTTP 404 hiện `Post not found.`.",
    "TC-C02-02": "Request chi tiết bị chặn như khi mất mạng. Giao diện báo lỗi tải và có nút thử lại.",
    "TC-C02-03": "HTTP 500 hiện lỗi tải và có nút thử lại.",
    "TC-C02-04": "Thử lại sau lỗi kết nối, nhận HTTP 200 và hiện nội dung bài.",
    "TC-C02-05": "Chi tiết HTTP 200 hiển thị nội dung và tác giả.",
    "TC-C02-06": "Tuyến chi tiết từ tìm kiếm tiếp tục hiển thị nội dung và tác giả.",
    "TC-C01-01": "HTTP 200 với `{\"posts\":[]}` hiện lỗi tải và nút thử lại.",
    "TC-C01-02": "HTTP 200 với `[]` hiển thị `Empty post`.",
    "TC-C01-03": "Mảng hai bài hợp lệ hiển thị cả hai nội dung.",
    "TC-C01-04": "Thử lại sau phản hồi sai định dạng và hiển thị danh sách đã phục hồi.",
    "TC-C01-05": "Mảng chứa hàng `{}` hiển thị lỗi tải và nút thử lại.",
    "TC-C01-06": "Hồ sơ công khai hiển thị bài tải được và đúng số bài.",
}
BASELINE_FAILURES = {
    "TC-C03-01": "Lượt chọn B thay thế A trong bản nháp.",
    "TC-C03-02": "Chỉ còn năm ảnh của lượt thứ hai.",
    "TC-C03-03": "Lượt ba ảnh thay thế tám ảnh cũ và thiếu báo lỗi giới hạn tổng.",
    "TC-C03-05": "Multipart chỉ gửi B. Bản nháp và bảng tin kiểm soát cùng chỉ hiện B.",
    "TC-C03-05-LIVE": "Multipart chỉ gửi B và chi tiết đọc lại từ Spring Boot có một ảnh B.",
    "TC-C03-06": "Sau khi thêm lại A, ảnh B biến mất khỏi bản nháp.",
    "TC-C02-02": "Request chi tiết bị chặn nhưng giao diện báo không tìm thấy và thiếu nút thử lại.",
    "TC-C02-03": "HTTP 500 hiện không tìm thấy và thiếu nút thử lại.",
    "TC-C02-04": "Trang báo không tìm thấy sau lỗi kết nối. Thiếu nút thử lại để phục hồi.",
    "TC-C01-01": "JSON sai định dạng vẫn hiện `Empty post` và thiếu nút thử lại.",
    "TC-C01-04": "Lần tải đầu hiện `Empty post`. Thiếu nút thử lại để phục hồi.",
    "TC-C01-05": "Hàng `{}` đi vào nhánh thẻ bài và thiếu thông báo lỗi tải.",
}
IMAGE_LABELS = {
    "draft": "Ảnh bản nháp",
    "feed": "Ảnh bảng tin",
    "reloaded": "Ảnh chi tiết đọc lại",
    "failure": "Ảnh trước thử lại",
    "recovered": "Ảnh sau phục hồi",
    "C01_feed_error": "Ảnh lỗi bảng tin C01",
    "C01_feed_retry": "Ảnh bảng tin C01 sau thử lại",
    "C02_detail_error": "Ảnh lỗi tải chi tiết C02",
    "C02_detail_retry": "Ảnh chi tiết C02 sau thử lại",
    "C02_real_404": "Ảnh chi tiết C02 khi API trả 404",
}
TABLE_HEAD = [
    "| Yêu cầu | Mã test | Giai đoạn | Kết quả | Minh chứng xác nhận | Tệp |",
    "| --- | --- | --- | --- | --- | --- |",
]


def link(path, evidence, label):
    relative_path = quote(path.relative_to(evidence).as_posix(), safe="/-._")
    return f"[{label}]({relative_path})"


def observation(result):
    test_id = result["test"]
    phase = result["phase"]
    status = result["status"]
    if status == "PASS":
        if test_id == "TC-C03-05-LIVE" and phase == "Integration":
            return (
                "Đăng, đọc lại A và B đúng bytes. C01 và C02 phục hồi qua API thật "
                "sau lỗi chèn có kiểm soát. Bài thiếu nhận HTTP 404 từ backend."
            )
        return PROOFS.get(test_id, "Đạt các kiểm tra ghi trong kết quả JSON.")
    if status == "FAIL":
        if phase == "Before" and test_id in BASELINE_FAILURES:
            return BASELINE_FAILURES[test_id]
        return "Có phép kiểm không đạt. Xem kết quả JSON để biết bước và giá trị quan sát."
    if status == "BLOCKED":
        return "Lượt chạy bị chặn. Xem nguyên nhân trong kết quả JSON."
    return "Xem trạng thái thực thi trong kết quả JSON."


def case_row(path, evidence):
    result = json.loads(path.read_text(encoding="utf-8-sig"))
    test_id = result["test"]
    phase = result["phase"]
    requirement = test_id.split("-")[1]
    isolated = "isolated" in result.get("mode", "").lower()
    mode = "Tích hợp cô lập" if isolated else "HTTP có kiểm soát"
    if test_id == "TC-C03-05-LIVE" and phase == "Integration":
        requirement = "C03, C02, C01"

    artifacts = [link(path, evidence, "Kết quả JSON")]
    phase_directory = path.parent.parent
    log = phase_directory / "Logs" / f"{path.stem}.jsonl"
    if log.is_file():
        artifacts.append(link(log, evidence, "Log HTTP/console"))

    for name in result.get("screenshots", []):
        if Path(name).name != name or not name.startswith(path.stem):
            continue
        screenshot = phase_directory / "Screenshots" / name
        if screenshot.is_file():
            suffix = screenshot.stem.removeprefix(path.stem).lstrip("_")
            artifacts.append(link(screenshot, evidence, IMAGE_LABELS.get(suffix, "Ảnh giao diện")))

    return (
        f"| {requirement} | `{test_id}` | {phase} | {result['status']} | "
        f"{mode}. {observation(result)} | {', '.join(artifacts)} |"
    )


def test_results(evidence):
    for folder in FOLDERS.values():
        before = (evidence / folder / "Before" / "Tests").glob("TC-*_Before.json")
        after = (evidence / folder / "After" / "Tests").glob("TC-*_After.json")
        yield from sorted(
            (*before, *after),
            key=lambda path: (path.stem.rsplit("_", 1)[0], path.parent.parent.name != "Before"),
        )


def integration_results(evidence):
    browser = evidence / "Integration" / "Browser"
    for requirement in FOLDERS:
        yield from sorted((browser / requirement / "Tests").glob("TC-*_Integration.json"))


def integration_artifacts(evidence):
    integration = evidence / "Integration"
    extensions = {".csv", ".json", ".jsonl", ".log", ".md", ".txt", ".xml"}
    for path in sorted(integration.rglob("*")):
        if "Browser" not in path.relative_to(integration).parts and path.is_file():
            if path.suffix.lower() in extensions:
                yield path


def build_index(evidence):
    lines = [
        "# Mục lục minh chứng bảo trì hiệu chỉnh",
        "",
        "Ảnh chụp từ giao diện SoulSpace chạy trên Chromium, khung nhìn 1440 × 1000. "
        "Kết quả JSON ghi phiên bản mã, chế độ chạy, trạng thái và điều đã quan sát. "
        "Log trình duyệt ghi các sự kiện HTTP và cảnh báo console liên quan.",
        "",
        "Chế độ **HTTP có kiểm soát** dùng ứng dụng Vite thật với phản hồi hoặc lỗi mạng "
        "do Playwright điều khiển. Chế độ **tích hợp cô lập** dùng Spring Boot và PostgreSQL thử nghiệm, "
        "với kho ảnh mô phỏng và fixture hàng đợi. Lượt tích hợp C03, C02, C01 chèn riêng lỗi đọc "
        "để kiểm tra phục hồi qua API thật.",
        "",
        "Tên ảnh có hậu tố `draft` cho bản nháp, `feed` cho bảng tin, `reloaded` cho chi tiết "
        "đọc lại, `failure` cho màn hình trước thử lại và `recovered` cho kết quả đã phục hồi. "
        "Ảnh tích hợp có thêm mã yêu cầu và bước thực hiện trong tên.",
        "",
        "## Đối chứng trước và sau bảo trì",
        "",
        *TABLE_HEAD,
        *(case_row(path, evidence) for path in test_results(evidence)),
        "",
        "## Kiểm chứng trình duyệt trên phiên bản tích hợp",
        "",
        *TABLE_HEAD,
        *(case_row(path, evidence) for path in integration_results(evidence)),
        "",
        "## Báo cáo, log và dữ liệu đối soát tích hợp",
        "",
        *(f"- {link(path, evidence, path.name)}" for path in integration_artifacts(evidence)),
        "",
        "## Bản vá theo yêu cầu",
        "",
    ]
    for requirement, folder in FOLDERS.items():
        path = evidence / folder / "Changes.patch"
        if path.is_file():
            lines.append(f"- {link(path, evidence, f'Bản vá {requirement}')}")

    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    (EVIDENCE / "Evidence_Index.md").write_text(build_index(EVIDENCE), encoding="utf-8")
