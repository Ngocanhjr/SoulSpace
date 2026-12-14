import json
from datetime import datetime
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT.parent / "Perfective_Maintenance"
RUNTIME = ROOT / "runtime"

TITLES = {
    "HT01": "Tìm kiếm và lọc bài viết cá nhân",
    "HT02": "Phân trang bảng tin và tải thêm",
    "HT03": "Đánh dấu tất cả thông báo đã đọc",
}

CASES = {
    "HT01": {
        "01": ("Tìm và lọc trên trang cá nhân", "Kết hợp từ khóa với quyền riêng tư trả đúng một bài. Không khớp hiển thị trạng thái rỗng. Xóa điều kiện khôi phục 23 bài."),
        "02": ("Truy vấn API theo từ khóa và quyền xem", "Tìm chuỗi con không phân biệt hoa thường. Điều kiện công khai và riêng tư được áp dụng ở server. Ký tự % và _ được xử lý theo nghĩa đen."),
        "03": ("Quyền truy cập và hồ sơ công khai", "A hoặc B truy vấn danh sách riêng của người kia nhận 403. Hồ sơ công khai B chỉ hiển thị bài công khai."),
        "04": ("Kiểm tra đầu vào không hợp lệ", "Quyền xem ngoài tập hợp cho phép và từ khóa dài hơn 200 ký tự trả HTTP 400."),
    },
    "HT02": {
        "01": ("Tải các đợt trên trang Home", "Hiển thị 10, rồi 20, rồi 23 bài. Nút tải thêm biến mất khi hết dữ liệu."),
        "02": ("Các trang API và thứ tự bài cùng thời điểm", "API trả 10/10/3 bài công khai, đúng thứ tự và không lặp UUID."),
        "03": ("Tương thích API mảng và hồ sơ công khai", "Feed bỏ tham số và API hồ sơ công khai giữ dạng mảng. Hồ sơ B hiển thị đúng bài."),
        "04": ("Dữ liệu 0 và 20 bài, đầu vào sai", "Danh sách rỗng và trang cuối có cursor null. Đầu vào sai trả HTTP 400."),
        "05": ("Bấm liên tiếp, mất kết nối và thử lại", "Mỗi lượt chỉ gửi một yêu cầu. Lỗi giữ bài cũ. Thử lại nối đúng trang tiếp theo."),
    },
    "HT03": {
        "01": ("Thao tác trong menu và tải lại trang", "Một lệnh đọc 23 thông báo. Badge biến mất và trạng thái được lưu sau khi tải lại."),
        "02": ("Mục ngoài trang đầu, người nhận khác và mục ẩn", "Bốn mục trang hai cũng thành đã đọc. Thông báo của B, mục ẩn và mốc đã đọc cũ giữ nguyên."),
        "03": ("Tính lặp an toàn, phiên và CSRF", "Gọi lại trả 0 mục đổi. Thiếu CSRF nhận 403 và khách có CSRF nhận 401."),
        "04": ("Lỗi đường truyền khi đánh dấu hàng loạt", "Hiển thị lỗi và giữ 23 mục chưa đọc cả trên giao diện lẫn server."),
    },
}
for tests in CASES.values():
    tests["RG"] = ("Đăng nhập, hồ sơ và thao tác tương tác", "Đăng nhập, xem hồ sơ, thích, bình luận và đăng lại bài demo qua API thật.")
    tests["CREATE"] = ("Tạo bài mới", "Tạo bài qua API trả HTTP 200 và có thể dọn bài đã tạo.")

IMAGES = {
    "HT01": {
        "Before": {"01-bai-ca-nhan": "Trang cá nhân hiển thị danh sách bài của A. Vùng bên dưới thẻ Posts chưa có ô tìm hoặc bộ lọc quyền xem."},
        "After": {
            "01-bai-ca-nhan": "Trang cá nhân có ô từ khóa, bộ chọn quyền xem và thao tác áp dụng hoặc xóa điều kiện.",
            "02-tim-loc-rieng-tu": "Từ khóa aURorA kết hợp với Only me. Kết quả chỉ còn bài Aurora riêng tư của tài khoản A.",
            "03-khong-khop": "Sau khi áp dụng từ khóa không có trong dữ liệu, trang hiển thị trạng thái không có bài khớp.",
        },
    },
    "HT02": {
        "Before": {"01-tai-toan-bo": "Giao diện Home ở lần tải đầu. API và kết quả đếm thẻ xác nhận trang đã tải 23 bài dù khung nhìn chỉ thấy phần đầu danh sách."},
        "After": {
            "01-dot-dau": "Cuối đợt đầu, nút Load more cho biết bảng tin còn trang tiếp theo. Kết quả đếm ghi nhận 10 thẻ.",
            "02-dot-hai": "Cuối đợt thứ hai, lần bấm đầu đã nối thêm 10 thẻ. Nút Load more vẫn hiện vì còn ba bài.",
            "03-dot-cuoi": "Sau đợt thứ ba, danh sách có đủ 23 thẻ và điều khiển tải thêm đã biến mất.",
            "04-loi-tai-them": "Sau khi chủ động ngắt một yêu cầu tải thêm, danh sách cũ vẫn hiển thị cùng thông báo lỗi và nút thử lại.",
        },
    },
    "HT03": {
        "Before": {"01-truoc-thao-tac": "Menu thông báo của A có 23 mục chưa đọc, hiển thị dấu chưa đọc trên từng dòng và chưa có lệnh đánh dấu hàng loạt."},
        "After": {
            "01-truoc-thao-tac": "Cùng bộ dữ liệu với 23 mục chưa đọc. Menu có lệnh Mark all as read.",
            "02-da-doc": "Ngay sau khi cập nhật, badge và dấu chưa đọc biến mất. Lệnh hàng loạt được vô hiệu hóa vì số mục chưa đọc bằng 0.",
            "03-sau-tai-lai": "Menu mở lại sau khi làm mới trang. Badge và dấu chưa đọc vẫn vắng mặt, phù hợp với dữ liệu đã lưu.",
            "04-loi-cap-nhat": "Khi yêu cầu bị ngắt tại trình duyệt, menu báo lỗi và giữ nguyên badge 23.",
        },
    },
}
NOTES = {
    "HT01": {
        "description": "Bổ sung tìm kiếm theo nội dung và lọc theo quyền xem trong mục bài viết của tài khoản đang đăng nhập. Khi số bài tăng, người dùng có thể thu hẹp danh sách để tìm lại một bài cũ.",
        "baseline": "Trang cá nhân của A hiển thị 23 bài, trong đó có một bài riêng tư. Gửi từ khóa và quyền xem đến API vẫn trả cả 23 bài. API của hồ sơ công khai B chỉ trả bài công khai đã nạp cho B.",
        "cause": "Trang cá nhân gọi API danh sách khi tải hồ sơ. Controller chỉ chuyển mã tác giả và người đang xem. Repository sắp xếp theo thời điểm và UUID, chưa áp dụng điều kiện nội dung hoặc quyền xem.",
        "impact": "Thay đổi đi qua trình bày hồ sơ cá nhân, API, service và truy vấn bảng blogs. Quyền chủ sở hữu phải được kiểm trước khi thực hiện truy vấn. Thao tác sửa nội dung và đổi quyền xem cần đồng bộ với điều kiện đang áp dụng.",
        "spec": "Chấp nhận từ khóa tùy chọn tối đa 200 ký tự sau khi bỏ khoảng trắng hai đầu, đồng thời cho chọn tất cả, công khai hoặc chỉ mình tôi. Cho biết khi không có kết quả và cho xóa điều kiện. Từ chối tham số sai và truy cập ngoài phạm vi.",
        "design": "Giao diện giữ điều kiện đang nhập cho đến khi bấm áp dụng. Server lọc theo chủ sở hữu, quyền xem và chuỗi con không phân biệt hoa thường. Điều kiện là tham số của truy vấn. Hủy lần tải cũ khi người dùng đổi điều kiện hoặc rời trang.",
        "implementation": "UserPage thêm biểu mẫu tìm lọc, quản lý lần tải danh sách riêng và đồng bộ kết quả khi sửa bài hoặc đổi quyền xem. BlogController.own nhận tham số mới, BlogService.own kiểm quyền và dữ liệu, còn BlogRepository.findOwnMatching áp dụng điều kiện. CSS của trang cá nhân bố trí biểu mẫu.",
        "after": "Kịch bản dùng cùng hai bài chứa Aurora 100%_. Khi lọc kèm quyền riêng tư, kết quả mong đợi là một bài của A. API còn được kiểm tra với quyền công khai, ký tự đặc biệt và truy cập chéo giữa A và B.",
        "compare": "Cùng request tìm bài Aurora riêng tư, số kết quả giảm từ 23 xuống 1. Ở cả hai phiên bản, A nhận 403 khi yêu cầu danh sách riêng của B và vẫn xem được bài công khai trên hồ sơ B.",
    },
    "HT02": {
        "description": "Chia bảng tin thành các lượt tải để người đọc có thể bắt đầu với một nhóm bài và tải tiếp khi cần.",
        "baseline": "Với bộ dữ liệu 23 bài công khai, Home dựng 23 thẻ ở lần đầu. API trả mảng 23 phần tử dù đã gửi limit=10.",
        "cause": "BlogService.feed gọi truy vấn lấy toàn bộ bài công khai. ListPost nhận một mảng và hiển thị mọi phần tử, chưa có hợp đồng phân trang hoặc trạng thái tải thêm.",
        "impact": "ListPost cũng được hồ sơ công khai dùng để hiển thị bài của tác giả. Thay đổi phải giữ hợp đồng mảng của hồ sơ và thao tác thích, bình luận, đăng lại trên các thẻ đã tải.",
        "spec": "Home tải 10 bài mỗi lượt. API phân trang nhận giới hạn trong khoảng 1–50 và trả cursor cho trang kế tiếp. Nút tải thêm biến mất khi hết dữ liệu. Khi lỗi ở lượt tiếp theo, trang giữ các thẻ đã có và cho thử lại.",
        "design": "Truy vấn theo thứ tự giảm dần của thời điểm tạo và UUID. Cursor ghi cặp giá trị của hàng cuối và truy vấn lấy thêm một hàng để xác định còn dữ liệu. Chọn chế độ phân trang khi có tham số limit để duy trì phản hồi dạng mảng cho các lời gọi cũ.",
        "implementation": "BlogController bổ sung ánh xạ khi có limit. BlogService dựng FeedPage và cursor. BlogRepository truy vấn giới hạn và tìm trang sau. HomePage bật phân trang trong ListPost. Thành phần này nối các hàng mới và dùng trạng thái yêu cầu để chặn bấm lặp.",
        "after": "Với 23 bài có cùng thời điểm tạo, ba lượt phải trả 10, 10 và 3 bài theo UUID. Kiểm tra thêm với dữ liệu rỗng, đúng hai trang, cursor sai và lỗi tải có chủ đích.",
        "compare": "Lượt đầu của Home giảm từ 23 xuống 10 bài. Hai lượt sau bổ sung 13 bài còn lại khi người đọc yêu cầu. Log ghi kích thước thân HTTP của từng phản hồi. Tốc độ tải chưa được đo.",
    },
    "HT03": {
        "description": "Bổ sung thao tác đánh dấu đã đọc toàn bộ thông báo mà tài khoản hiện tại được phép xem.",
        "baseline": "Menu của A hiển thị 23 mục chưa đọc. Chọn một thông báo chưa đọc mở bài được liên kết và giảm badge còn 22. Bốn mục chưa tải ở trang hai vẫn chưa đọc.",
        "cause": "NotificationService có truy vấn danh sách và lệnh cập nhật theo UUID của một thông báo. Menu chỉ gọi lệnh này khi người dùng chọn một dòng.",
        "impact": "Thao tác chạm đến trạng thái read_at trong PostgreSQL, bộ đếm tại thanh điều hướng và danh sách đang hiển thị. Phạm vi phải dùng cùng điều kiện khả kiến như truy vấn danh sách và tài khoản từ phiên đăng nhập.",
        "spec": "Một yêu cầu đọc cả các mục khả kiến chưa tải. Giữ mốc đọc cũ, giữ nguyên thông báo của tài khoản khác và mục ẩn. Gọi lại báo số cập nhật bằng 0. Khi mạng lỗi, giữ badge và hiển thị lỗi.",
        "design": "Dùng một câu UPDATE trong giao dịch, lọc hàng chưa đọc theo người nhận và điều kiện khả kiến hiện có. Giao diện tải lại danh sách từ server sau khi cập nhật thành công để đồng bộ cả số chưa đọc và trạng thái từng mục.",
        "implementation": "NotificationController thêm tuyến PATCH read-all. NotificationService.markAllRead thực hiện cập nhật và trả số hàng. Notifications thêm mục thao tác, khóa khi đang gửi, tải trạng thái mới và hiển thị thông báo lỗi.",
        "after": "Thử với 24 thông báo khả kiến của A, trong đó có 23 mục chưa đọc trước khi chạy. B có một mục riêng. Mục ẩn và dấu thời gian cũ được đối chiếu bằng dữ liệu API và truy vấn kiểm tra trên PostgreSQL demo.",
        "compare": "Cùng 23 mục chưa đọc ban đầu, thao tác đơn lẻ của bản gốc giảm bộ đếm còn 22. Một lần thao tác hàng loạt giảm bộ đếm về 0. Kết quả đọc lại cả hai trang xác nhận các hàng ngoài trang đầu cũng đã được cập nhật.",
    },
}

BOOT_PATTERN = re.compile(r"Tomcat started|Started SoulspaceApplication")
JUNIT_PATTERN = re.compile(r"^\[(?:INFO|ERROR)\] (?:Tests run:|BUILD (?:SUCCESS|FAILURE))")
FRONTEND_PATTERN = re.compile(r"(?:^\s*[#ℹ] (?:tests|pass|fail|skipped)\b|vite v|built in|error during build)")
SENSITIVE = re.compile(r"(?i)password|token|sessioncookie|set-cookie|authorization")


def read_result(feature, phase):
    p = CATALOG / feature / phase / "Tests" / "Ket-qua.json"
    if not p.exists():
        return {}
    data = json.loads(p.read_text(encoding="utf-8"))
    return {case["mã"]: case for case in data["ca"]}


def write(path, content):
    path.write_text(content.strip() + "\n", encoding="utf-8")


def clean_cell(text):
    normalized = " ".join(text.split()).replace("|", "\\|")
    return re.sub(r"; (\w)", lambda match: ". " + match[1].upper(), normalized)


def matrix(feature, prefix=""):
    before, after = (read_result(feature, phase) for phase in ("Before", "After"))
    rows = [
        "| Mã test | Nội dung kiểm thử | Kết quả mong đợi | Trước bảo trì | Sau bảo trì | Minh chứng | Trạng thái |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for suffix, (name, expected) in CASES[feature].items():
        code = f"{feature}-{suffix}"
        have_before = before.get(code, {})
        have_after = after.get(code, {})
        old = have_before.get("quan sát", "Chưa chạy.")
        if have_before.get("trạng thái") == "Chưa hỗ trợ":
            old = "Chưa hỗ trợ. " + old
        new = have_after.get("quan sát", "Chưa chạy.")
        status = have_after.get("trạng thái", "Chưa chạy")
        if suffix == "CREATE" and have_before.get("trạng thái") == status == "Không đạt":
            status = "Không đạt từ bản gốc"
        refs = (f"[Trước]({prefix}Before/Tests/Ket-qua.json), "
                f"[Sau]({prefix}After/Tests/Ket-qua.json)")
        rows.append("| " + " | ".join(clean_cell(str(value)) for value in [
            code, name, expected, old, new, refs, status]) + " |")
    return "\n".join(rows)


def image_block(feature, phase):
    lines = []
    for number, (name, caption) in enumerate(IMAGES[feature][phase].items(), start=1):
        relative = f"{phase}/Images/{name}.png"
        if (CATALOG / feature / relative).is_file():
            lines.extend([f"![{caption}]({relative})", "", f"*Hình {phase == 'After' and 'S' or 'T'}{number}. {caption}*", ""])
    return "\n".join(lines)


def first_feed_size(phase):
    path = CATALOG / "HT02" / phase / "Logs" / "API.json"
    if not path.exists():
        return None
    for event in json.loads(path.read_text(encoding="utf-8")):
        if event["path"] == "/api/v1/soulspaces?limit=10" and event["status"] == 200:
            return event["response_bytes"]
    return None


def log_excerpt(feature, phase):
    if phase == "Before":
        sources = ["backend-Before-final.log", "frontend-ready.log", "regression-final-Before.log",
                   "node-final-Before.log", "build-final-Before.log"]
    else:
        backend_log = "backend-HT02-final.log" if feature == "HT02" else f"backend-{feature}.log"
        sources = [backend_log, "frontend-ready.log", f"regression-{feature}.log",
                   f"node-{feature}.log", f"build-{feature}.log"]
    lines = []
    for index, source in enumerate(sources):
        p = RUNTIME / source
        if not p.exists():
            continue
        content = p.read_text(encoding="utf-8", errors="replace").splitlines()
        pattern = [BOOT_PATTERN, re.compile(r"VITE .*ready|Local:"), JUNIT_PATTERN,
                   FRONTEND_PATTERN, FRONTEND_PATTERN][index]
        items = [s for s in content if pattern.search(s) and not SENSITIVE.search(s)]
        if items:
            lines.append(f"Trích từ {source}")
            lines.extend(items[:2] if index == 0 else items)
            lines.append("")
    pglog = RUNTIME / "postgres-demo.log"
    apilog = CATALOG / feature / phase / "Logs" / "API.json"
    if pglog.exists() and apilog.exists():
        events = json.loads(apilog.read_text(encoding="utf-8"))
        for event in events:
            if event.get("method") == "POST" and event.get("path") == "/api/v1/blogs" and event.get("status") == 500:
                timestamp = event["response"].get("timestamp")
                if timestamp:
                    observed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                    for row in pglog.read_text(encoding="utf-8", errors="replace").splitlines():
                        match = re.search(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+) UTC .*ERROR:", row)
                        if match and "blog_embedding_jobs" in row:
                            logged = datetime.fromisoformat(match[1] + "+00:00")
                            if 0 <= (observed - logged).total_seconds() < 1.5:
                                lines.extend(["Trích lỗi PostgreSQL tương ứng với ca tạo bài", row, ""])
    write(CATALOG / feature / phase / "Logs" / "Chay-he-thong.txt", "\n".join(lines))


def report(feature):
    title = TITLES[feature]
    spec = NOTES[feature]
    before = image_block(feature, "Before")
    after = image_block(feature, "After")
    refs = """- [API trước bảo trì](Before/Logs/API.json) · [API sau bảo trì](After/Logs/API.json)
- [Trích log trước bảo trì](Before/Logs/Chay-he-thong.txt) · [Trích log sau bảo trì](After/Logs/Chay-he-thong.txt)
- [Kịch bản kiểm thử](Before/Tests/Kich-ban.md) · [Thiết kế chi tiết](Changes/Phan-tich.md) · [Phiên bản Git](Changes/Revision.txt)"""
    if (CATALOG / feature / f"Changes/{feature}.patch").exists():
        refs += f" · [Patch {feature}](Changes/{feature}.patch)"
    result = read_result(feature, "After")
    results_text = "\n".join(
        f"- {case_id}. {case['quan sát']}"
        for case_id, case in result.items() if case_id.endswith(("-01", "-02")) and case["trạng thái"] == "Đạt"
    )
    feature_results = [result.get(f"{feature}-{suffix}", {}).get("trạng thái")
                       for suffix in CASES[feature] if suffix != "CREATE"]
    handoff = ("Các ca chức năng trong phạm vi và luồng tương tác với bài đã có đạt tiêu chí trong môi trường demo."
               if all(status == "Đạt" for status in feature_results) else
               "Còn ca chức năng hoặc hồi quy trong phạm vi cần xử lý hoặc kiểm chứng, theo trạng thái ở bảng.")
    create = result.get(f"{feature}-CREATE", {}).get("trạng thái")
    earlier_create = read_result(feature, "Before").get(f"{feature}-CREATE", {}).get("trạng thái")
    if create == earlier_create == "Không đạt":
        handoff += " API tạo bài trả HTTP 500 ở cả hai phiên bản do thiếu bảng được nêu trong trích log PostgreSQL."
    comparison = spec["compare"]
    if feature == "HT02":
        old_bytes, new_bytes = (first_feed_size(phase) for phase in ("Before", "After"))
        if old_bytes is not None and new_bytes is not None:
            comparison += (f" Cùng request `?limit=10`, thân phản hồi HTTP có {old_bytes} byte ở bản gốc "
                           f"và {new_bytes} byte sau bảo trì.")
    write(CATALOG / feature / "Report.md", f"""# {feature} {title}

## 1. Mô tả yêu cầu bảo trì

{spec["description"]}

## 2. Hiện trạng trước bảo trì

{spec["baseline"]}

{before}
## 3. Nguyên nhân và hạn chế

{spec["cause"]}

## 4. Phân tích sự tác động

{spec["impact"]}

## 5. Đặc tả yêu cầu

{spec["spec"]}

## 6. Thiết kế giải pháp

{spec["design"]}

## 7. Thực hiện bảo trì

{spec["implementation"]}

{refs}

## 8. Kết quả sau bảo trì

{spec["after"]}

{results_text}

{after}
## 9. Kiểm thử và đánh giá

Các lượt kiểm thử dùng cùng máy cục bộ, PostgreSQL 17.12, Java 21.0.10, Vite 7.2.6 và Chromium ở kích thước 1440 × 960. Hai tài khoản và các bài viết đều thuộc dữ liệu demo. Script gửi yêu cầu đến ứng dụng đang chạy và lấy ảnh trực tiếp từ trình duyệt.

{matrix(feature)}

## 10. So sánh trước và sau bảo trì

{comparison}

## 11. Kết luận

{handoff} [Rà soát hồ sơ](../Ra-soat.md).
""")
    for phase in ("Before", "After"):
        log_excerpt(feature, phase)


def main():
    for feature in TITLES:
        report(feature)
    write(CATALOG / "Bang-doi-chieu.md",
          "# Bảng đối chiếu kiểm thử\n\n" + "\n\n".join(
              f"## {feature} — {title}\n\n{matrix(feature, feature + '/')}"
              for feature, title in TITLES.items()))


if __name__ == "__main__":
    main()

