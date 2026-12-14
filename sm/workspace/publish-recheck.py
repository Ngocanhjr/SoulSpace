from collections import Counter
from math import ceil
from pathlib import Path
from statistics import median
import json
import re
import runpy

WORK = Path(__file__).resolve().parent
CATALOG = WORK.parent / "Perfective_Maintenance"
OUT = CATALOG / "Kiem-chung-bo-sung"
RUN = WORK / "runtime/recheck"
BACKUPS = RUN / "markdown-ban-dau"
FOLD = "Kiem-chung-bo-sung"
EXISTING = runpy.run_path(str(WORK / "make-reports.py"))
TITLES = EXISTING["TITLES"]
CASES = EXISTING["CASES"]
VERSIONS = ("Goc", "HT01", "HT02", "HT03", "Tich-hop")


def read(path):
    return path.read_text(encoding="utf-8")


def parsed(path):
    return json.loads(read(path))


def write(path, content):
    path.write_text(content.strip() + "\n", encoding="utf-8")


def original(relative):
    path = BACKUPS / relative
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((CATALOG / relative).read_bytes())
    return read(path)


def section(markdown, heading, content):
    marker = f"\n## {heading}\n"
    prefix, _, tail = markdown.partition(marker)
    assert tail
    next_heading = tail.find("\n## ")
    remainder = tail[next_heading:] if next_heading != -1 else ""
    return prefix + marker + "\n" + content.strip() + "\n\n" + remainder.lstrip("\n")


def path_cases(version, feature):
    phase = "Before" if version == "Goc" else "After"
    return f"{version}/{feature}/{phase}/Tests/Ket-qua.json"


def result_for(version, feature):
    cases = parsed(OUT / path_cases(version, feature))["ca"]
    return {row["mã"]: row for row in cases}


def label_results(rows):
    counts = Counter(row["trạng thái"] for row in rows.values())
    return ", ".join(f"{count} {label.lower()}" for label, count in counts.items())


def cell(text):
    return EXISTING["clean_cell"](text)


def latest_table(feature):
    variants = ["Goc", feature, "Tich-hop"]
    stages = [result_for(v, feature) for v in variants]
    lines = [
        "| Mã test | Nội dung kiểm thử | Kết quả mong đợi | Bản gốc | Nhánh riêng | Bản tích hợp | Minh chứng | Trạng thái |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for suffix, (name, expected) in CASES[feature].items():
        case_id = feature + "-" + suffix
        records = [s[case_id] for s in stages]
        facts = [record["quan sát"] if record["trạng thái"] == "Đạt"
                 else record["trạng thái"] + ". " + record["quan sát"] for record in records]
        links = " · ".join(f"[{display}]({FOLD}/{path_cases(v, feature)})" for v, display
                           in zip(variants, ["Gốc", "Riêng", "Tích hợp"], strict=True))
        values = [case_id, name, expected, *facts, links, records[-1]["trạng thái"]]
        lines.append("| " + " | ".join(cell(t) for t in values) + " |")
    return "\n".join(lines)


def performance():
    metrics = {}
    for label in ("Goc", "HT02", "Tich-hop"):
        data = parsed(OUT / label / "HT02-do-tho.json")
        records = data["samples"]
        milliseconds = sorted(row["ms"] for row in records)
        posts, sizes = ({row[k] for row in records} for k in ("posts", "bytes"))
        assert len(records) == 60 and len(posts) == len(sizes) == 1
        assert all(record["status"] == 200 for record in records)
        metrics[label] = {"posts": posts.pop(), "bytes": sizes.pop(), "p50": median(milliseconds),
                          "p95": milliseconds[ceil(0.95 * len(milliseconds)) - 1],
                          "medians": [median(row["ms"] for row in records if row["block"] == block)
                                          for block in (1, 2, 3)],
                          "route": data["route"]}
    display = {"Goc": "Gốc", "HT02": "HT02 riêng", "Tich-hop": "Tích hợp"}
    rows = []
    for label, values in metrics.items():
        block = " / ".join(f"{number:.2f}" for number in values["medians"])
        rows.append(f"| {display[label]} | `{values['route']}` | {values['posts']} | {values['bytes']} | "
                    f"{values['p50']:.2f} | {values['p95']:.2f} | {block} | [60 mẫu]({label}/HT02-do-tho.json) |")
    drop = 100 * (1 - metrics["HT02"]["bytes"] / metrics["Goc"]["bytes"])
    write(OUT / "Hieu-nang-HT02.md", f"""# Đo lượt tải đầu của HT02

Giữ cùng PostgreSQL demo, tài khoản A, 23 bài công khai, hai bài riêng tư và bộ dữ liệu trước khi thao tác giao diện. Mỗi bản gọi đúng endpoint mà Home sử dụng. Backend chạy trên loopback, dùng kết nối HTTP tái sử dụng và gửi `Accept-Encoding: identity`. Mỗi bản có 10 yêu cầu làm nóng và 3 đợt, mỗi đợt 20 yêu cầu đo tuần tự. Trong lúc đo, runner chưa khởi động Vite hoặc JUnit.

Đồng hồ bắt đầu trước khi gửi GET và dừng khi client đã nhận toàn bộ thân phản hồi. Kích thước là số byte của thân JSON. P95 lấy theo hạng gần nhất. Các số thời gian dưới đây dùng mili giây.

| Phiên bản | Endpoint lượt đầu | Số bài | Byte | Trung vị | P95 | Trung vị từng đợt | Số đo thô |
| --- | --- | --- | --- | --- | --- | --- | --- |
{chr(10).join(rows)}

Ở lượt đầu, nhánh HT02 giảm từ {metrics["Goc"]["posts"]} xuống {metrics["HT02"]["posts"]} bài và giảm {drop:.1f}% dung lượng JSON. Bản tích hợp trả {metrics["Tich-hop"]["posts"]} bài. Thời gian trên máy cục bộ thay đổi theo từng đợt. Phép đo này dành cho API và chưa đo thời gian hiển thị đủ trang hay tải dưới nhiều người dùng.
""")
    return metrics, drop


def java_methods(suites):
    return {(suite["class"].split(".")[-1], method) for suite in suites
            for method in suite["failed_methods"]}


def java_tally(java):
    passed = java["tests"] - java["failures"] - java["errors"] - java["skipped"]
    return f"{passed}/{java['tests']}"


def run_log(label):
    selected = []
    rules = {
        f"backend-{label}.log": r"(?:Tomcat started|Started SoulspaceApplication|Schema .* is up to date)",
        f"vite-{label}.log": r"VITE .*ready",
        f"junit-{label}.log": r"^\[(?:INFO|ERROR)\] (?:Tests run:|BUILD (?:SUCCESS|FAILURE))",
        f"node-r2-{label}.log": r"^\S+ (?:tests|pass|fail|skipped) \d+$",
        f"build-r2-{label}.log": r"(?:building client environment|built in|Some chunks are larger than)",
    }
    for filename, pattern in rules.items():
        log = (RUN / filename).read_text(encoding="utf-8", errors="replace")
        items = [line for line in log.splitlines() if re.search(pattern, line)]
        if filename.startswith("node-"):
            items = [line.split(" ", 1)[1] for line in items]
        if filename.startswith("build-"):
            items = [line[line.index("built in"):] if "built in" in line else line for line in items]
        selected.extend([filename, *items, ""])
    write(OUT / label / "Trich-log.txt", "\n".join(selected))


def inventory():
    rows = []
    for label in VERSIONS:
        phase = "Before" if label == "Goc" else "After"
        for feature in TITLES:
            relative = f"{label}/{feature}/{phase}"
            root = OUT / relative
            if not root.exists():
                continue
            captions = EXISTING["IMAGES"][feature][phase]
            images = "<br>".join(f"[{p.stem}]({relative}/Images/{p.name}) · {captions[p.stem]}"
                                  for p in sorted((root / "Images").glob("*.png")))
            rows.append(f"| {label} | {feature} | {images} | "
                        f"[API]({relative}/Logs/API.json) · [Ca kiểm thử]({relative}/Tests/Ket-qua.json) |")
    write(OUT / "Danh-muc-minh-chung.md", """# Danh mục minh chứng bổ sung

Ảnh giao diện được chụp trên Chromium ở 1440 × 960. Các báo cáo theo yêu cầu giữ nguyên ảnh của đợt đầu. [Danh sách kiểm tra SHA-256 của minh chứng đợt đầu](SHA256-minh-chung-ban-dau.json).

| Phiên bản | Yêu cầu | Ảnh và chú thích | Kết quả |
| --- | --- | --- | --- |
""" + "\n".join(rows) + """

- Ảnh ca IT-01 ghi cùng một trang với bộ lọc trả một bài riêng tư và menu không còn dấu chưa đọc sau khi đánh dấu hàng loạt. [Ảnh](Tich-hop/Lien-thong/01-lien-thong.png) · [Kết quả](Tich-hop/Lien-thong/Ket-qua.json) · [API](Tich-hop/Lien-thong/API.json).
- Lượt đầu IT-01 hết thời gian chờ PATCH. Lượt tiếp theo chờ mục đánh dấu hàng loạt mở khóa sau khi menu tải xong rồi thực hiện thao tác. [Lượt đầu](Tich-hop/Lien-thong-luot-1/Ket-qua.json) · [API lượt đầu](Tich-hop/Lien-thong-luot-1/API.json).
- [Kết quả Java và frontend theo phiên bản](README.md#kết-quả-từng-phiên-bản) · [Đối chứng schema](Moi-truong/Flyway-va-schema.txt) · [Số đo HT02](Hieu-nang-HT02.md) · [Kiểm tra patch](Kiem-tra-patch.txt).
""")


def report_updates(feature, runs, metrics):
    relative = f"{feature}/Report.md"
    text = original(relative)
    history = ("### Minh chứng đợt đầu\n\n"
               "Các kết quả trong bảng này được ghi trước khi áp dụng bước thiết lập schema bổ sung. "
               "Kết quả sau khi phục hồi nằm ở phần kiểm chứng bên dưới.\n\n")
    text = text.replace("## 9. Kiểm thử và đánh giá\n\n", "## 9. Kiểm thử và đánh giá\n\n" + history, 1)
    links = [
        f"- Bản gốc với schema đã phục hồi. {label_results(result_for('Goc', feature))}. "
        f"[Kết quả](../{FOLD}/{path_cases('Goc', feature)}).",
        f"- Nhánh riêng. {label_results(result_for(feature, feature))}. "
        f"[Kết quả](../{FOLD}/{path_cases(feature, feature)}).",
        f"- Bản tích hợp. {label_results(result_for('Tich-hop', feature))}. "
        f"[Kết quả](../{FOLD}/{path_cases('Tich-hop', feature)}).",
    ]
    c = feature + "-CREATE"
    responses = [result_for(v, feature)[c] for v in ("Goc", feature, "Tich-hop")]
    create = ("API tạo và xóa bài văn bản đều trả HTTP 200 ở cả ba lượt sau khi bổ sung schema theo dự án."
              if all(r["trạng thái"] == "Đạt" for r in responses)
              else "Ca tạo bài còn điểm cần kiểm tra trong kết quả từng phiên bản.")
    block = "\n### Kiểm chứng bổ sung trên database đã phục hồi\n\n" + create + "\n\n"
    text = text.replace("\n## 10. ", block + "\n".join(links) + "\n\n## 10. ", 1)
    if feature == "HT02":
        text = text.replace("Tốc độ tải chưa được đo.", "Đợt đầu chưa ghi thời gian phản hồi.", 1)
        before, after = (metrics[label] for label in ("Goc", "HT02"))
        comparison = (f"Phép đo bổ sung dùng 60 mẫu mỗi bản. Lượt đầu giảm từ {before['posts']} xuống "
                      f"{after['posts']} bài và từ {before['bytes']} xuống {after['bytes']} byte. "
                      f"Trung vị từ {before['p50']:.2f} xuống {after['p50']:.2f} ms "
                      if after["p50"] < before["p50"] else
                      f"Phép đo bổ sung dùng 60 mẫu mỗi bản. Lượt đầu giảm từ {before['posts']} xuống "
                      f"{after['posts']} bài và từ {before['bytes']} xuống {after['bytes']} byte. "
                      f"Trung vị đổi từ {before['p50']:.2f} sang {after['p50']:.2f} ms ")
        comparison += f"trên máy demo. [Phương pháp, P95 và số đo thô](../{FOLD}/Hieu-nang-HT02.md)."
        text = text.replace("\n## 11. Kết luận", "\n" + comparison + "\n\n## 11. Kết luận", 1)
    conclusion = (f"{feature} đạt các ca riêng và trên nhánh tích hợp."
                  if all(row["trạng thái"] == "Đạt" for stage in (feature, "Tich-hop")
                         for row in result_for(stage, feature).values())
                  else f"Kết quả ca chưa đạt của {feature} được ghi trong lượt kiểm chứng bổ sung.")
    conclusion += (f" Java của bản tích hợp đạt {java_tally(runs['Tich-hop']['java'])} ca trong phạm vi. "
                   "[Kết quả và giới hạn](../Ra-soat.md).")
    text = section(text, "11. Kết luận", conclusion)
    write(CATALOG / relative, text)


def main():
    runs = {label: parsed(OUT / label / "Ket-qua-chay.json") for label in VERSIONS}
    # Windows can transcode the Node reporter glyph when PowerShell redirects output.
    # Recover only the numeric summary from each original run log.
    for label, values in runs.items():
        raw = (RUN / f"node-r2-{label}.log").read_text(encoding="utf-8", errors="replace")
        values["frontend"]["node"] = {match[1]: int(match[2])
            for match in re.finditer(r"^\S+ (tests|pass|fail|skipped) (\d+)$", raw, re.M)}
        build = values["frontend"]["vite_build"]
        if build:
            values["frontend"]["vite_build"] = build[build.index("built in"):]
        write(OUT / label / "Ket-qua-chay.json", json.dumps(values, ensure_ascii=False, indent=2))
    before_java = parsed(OUT / "Moi-truong/Java-thieu-bootstrap.json")
    legacy_log = read(WORK / "runtime/regression-final-Before.log")
    earlier_methods = set(re.findall(r"^\[ERROR\]\s+(\w+Tests)\.([A-Za-z0-9_]+):\d+", legacy_log, re.M))
    exact_methods = java_methods(before_java["suites"])
    repaired = java_methods(runs["Goc"]["java"]["suites"])
    if earlier_methods == exact_methods and not (exact_methods & repaired):
        method_note = f"Cả {len(exact_methods)} tên ca bị lỗi ở đợt đầu xuất hiện lại trong đối chứng thiếu bước thiết lập. Tất cả đạt khi dùng schema đầy đủ trên cùng commit gốc."
    else:
        method_note = f"Có {len(earlier_methods & exact_methods)}/{len(earlier_methods)} ca trùng lỗi với đợt đầu. Còn {len(exact_methods & repaired)} ca đối chứng không đạt trên bản gốc sau phục hồi."
    metrics, drop = performance()
    for label in VERSIONS:
        run_log(label)
    for feature in TITLES:
        report_updates(feature, runs, metrics)
    link = f"[Các lượt kiểm thử bổ sung]({FOLD}/README.md)"
    history = original("Bang-doi-chieu.md").split("\n", 1)[1].strip()
    history = re.sub(r"^## ", "### ", history, flags=re.M)
    bridge = parsed(OUT / "Tich-hop/Lien-thong/Ket-qua.json")[0]
    write(CATALOG / "Bang-doi-chieu.md", f"""# Bảng đối chiếu kiểm thử

## Lượt kiểm chứng bổ sung

Các bản trong bảng dùng cùng cách provision role, Flyway V1–V5 và script thiết lập schema của dự án. Các cột dưới đây ghi kết quả quan sát trên bản gốc, nhánh riêng và nhánh tích hợp.

""" + "\n\n".join(f"### {feature} {title}\n\n{latest_table(feature)}" for feature, title in TITLES.items()) + f"""

### Kiểm thử liên thông

| Mã test | Kết quả quan sát | Trạng thái | Minh chứng |
| --- | --- | --- | --- |
| IT-01 | {cell(bridge['quan sát'])} | {bridge['trạng thái']} | [Kết quả]({FOLD}/Tich-hop/Lien-thong/Ket-qua.json) · [API]({FOLD}/Tich-hop/Lien-thong/API.json) |

{link}.

IT-01 lượt đầu hết thời gian chờ PATCH khi kịch bản chưa chờ menu tải xong. Lượt sau thêm điều kiện chờ mục thao tác khả dụng trên cùng commit. [Kết quả lượt đầu]({FOLD}/Tich-hop/Lien-thong-luot-1/Ket-qua.json).

## Lượt kiểm chứng ban đầu

Lượt này lưu kết quả ở thời điểm database demo mới có Flyway V1–V5. Các kết quả HTTP 500 dưới đây là lịch sử, đã được đối chứng lại ở lượt bổ sung.

{history}
""")
    all_rows = [row for feature in TITLES for row in result_for("Tich-hop", feature).values()]
    result = Counter(row["trạng thái"] for row in all_rows)
    expected_core = int(before_java["tests"])
    git = runs["Tich-hop"]["commit"][:7]
    java_result = java_tally(runs["Tich-hop"]["java"])
    node = runs["Tich-hop"]["frontend"]["node"]
    initial_summary = original("Summary.md").split("\n", 1)[1].strip()
    initial_summary = initial_summary.replace("## Kiểm thử và minh chứng", "### Kết quả ban đầu")
    initial_summary = initial_summary.replace("## Tệp mã nguồn theo yêu cầu", "### Tệp mã nguồn theo yêu cầu")
    initial_summary = initial_summary.replace("## Môi trường và tái lập", "### Môi trường và tái lập đợt đầu")
    write(CATALOG / "Summary.md", f"""# Hồ sơ bảo trì hoàn thiện SoulSpace

## Kết quả kiểm chứng bổ sung

Nhánh `codex/perfective-integration` tại `{git}` tập hợp HT01–HT03 từ `959cecc`. Git tự hợp nhất các thay đổi trùng tệp và không báo xung đột. [Lịch sử tích hợp]({FOLD}/Git-tich-hop.txt).

Trên bản tích hợp, {result.get('Đạt', 0)}/{len(all_rows)} ca giao diện và API đạt. Ca liên thông IT-01 có trạng thái **{bridge['trạng thái']}**. Bộ frontend đạt {node.get('pass', 0)}/{node.get('tests', 0)} ca. Java đạt {java_result} ca trong phạm vi kiểm tra. [Bảng đối chiếu](Bang-doi-chieu.md) · {link}.

Trên bản gốc, cùng yêu cầu tạo bài trả HTTP 500 trước bước thiết lập schema và HTTP 200 sau bước đó. {method_note} [Đối chứng schema và API]({FOLD}/README.md#đối-chứng-môi-trường).

HT02 giảm thân phản hồi lượt đầu từ {metrics['Goc']['bytes']} xuống {metrics['HT02']['bytes']} byte ({drop:.1f}%) trên bộ dữ liệu demo. [Phép đo HT02]({FOLD}/Hieu-nang-HT02.md) · [Kịch bản demo](Demo.md) · [Rà soát hồ sơ](Ra-soat.md).

## Hồ sơ đợt đầu

{initial_summary}
""")
    java_rows = []
    for label in VERSIONS:
        info = runs[label]
        counts = info["frontend"]["node"]
        check = info["java"]
        features = tuple(TITLES) if label in ("Goc", "Tich-hop") else (label,)
        browser = Counter(row["trạng thái"] for feature in features
                          for row in result_for(label, feature).values())
        browser_result = ", ".join(f"{count} {status.lower()}" for status, count in browser.items())
        display = {"Goc": "Bản gốc", "Tich-hop": "Tích hợp"}.get(label, label)
        java_rows.append(f"| {display} | `{info['commit'][:7]}` | {browser_result} | {java_tally(check)} | "
                         f"{check['failures']} lỗi, {check['errors']} ngoại lệ, {check['skipped']} bỏ qua | "
                         f"{counts.get('pass', 0)}/{counts.get('tests', 0)} | "
                         f"{'Đạt' if info['frontend']['vite_build'] else 'Không đạt'} | "
                         f"[Chi tiết]({label}/Ket-qua-chay.json) · [Log]({label}/Trich-log.txt) |")
    new_images = sum(1 for _ in OUT.rglob("*.png"))
    write(OUT / "README.md", f"""# Kết quả kiểm chứng bổ sung

## Đối chứng môi trường

Bản `959cecc` gọi `EmbeddingJobRepository.enqueue` trong giao dịch tạo bài. Trước bước bổ sung schema, PostgreSQL đã áp dụng đủ năm migration Flyway và báo `public.blog_embedding_jobs` không tồn tại khi nhận POST. API trả 500. Truy vấn sau lỗi tìm thấy 0 bài khớp nội dung thử.

Trên cùng database và tiến trình backend, áp dụng nguyên file `semantic-search/scripts/setup-embeddings.sql` từ commit gốc. Lịch sử Flyway vẫn có cùng năm phiên bản. Role runtime có quyền ghi job, còn quyền tạo đối tượng schema thuộc migrator. POST sau đó trả 200, database ghi một bài mới với job `PENDING`. Xóa bài qua API trả 200 và xóa luôn job theo khóa ngoại. [Schema và log](Moi-truong/Flyway-va-schema.txt) · [Hai phản hồi](Moi-truong/API-doi-chung.json).

{method_note} Đối chứng Java có {before_java['tests']} ca, {before_java['failures']} thất bại và {before_java['errors']} lỗi thực thi. Bộ {expected_core} ca gồm 66 ca của đợt trước và 10 ca GoogleServiceTests. Tìm kiếm ngữ nghĩa và worker embedding nằm ngoài phạm vi. Worker được tắt khi chạy ứng dụng demo. [Mẫu database Java](Moi-truong/Template-Java.txt) · [Danh sách ca lỗi ở đối chứng](Moi-truong/Java-thieu-bootstrap.json).

## Kết quả từng phiên bản

| Phiên bản | Commit | Giao diện và API | Java đạt | Java không đạt hoặc bỏ qua | Node đạt | Vite build | Minh chứng |
| --- | --- | --- | --- | --- | --- | --- | --- |
{chr(10).join(java_rows)}

Ảnh, API và kết quả chức năng được phân theo yêu cầu trong từng phiên bản. Đợt bổ sung có {new_images} ảnh, tách khỏi 14 ảnh của đợt đầu.

- HT01 trên bản tích hợp. [Ca kiểm thử](Tich-hop/HT01/After/Tests/Ket-qua.json) · [API](Tich-hop/HT01/After/Logs/API.json) · [Ảnh lọc bài riêng tư](Tich-hop/HT01/After/Images/02-tim-loc-rieng-tu.png).
- HT02 trên bản tích hợp. [Ca kiểm thử](Tich-hop/HT02/After/Tests/Ket-qua.json) · [API](Tich-hop/HT02/After/Logs/API.json) · [Ảnh lượt đầu](Tich-hop/HT02/After/Images/01-dot-dau.png).
- HT03 trên bản tích hợp. [Ca kiểm thử](Tich-hop/HT03/After/Tests/Ket-qua.json) · [API](Tich-hop/HT03/After/Logs/API.json) · [Ảnh sau khi tải lại](Tich-hop/HT03/After/Images/03-sau-tai-lai.png).
- Ca liên thông và nhánh tích hợp. [Kết quả](Tich-hop/Lien-thong/Ket-qua.json) · [API](Tich-hop/Lien-thong/API.json) · [Ảnh giao diện](Tich-hop/Lien-thong/01-lien-thong.png) · [Lịch sử cherry-pick](Git-tich-hop.txt).
- [Phép đo HT02](Hieu-nang-HT02.md) · [Kiểm tra ba patch trên commit gốc](Kiem-tra-patch.txt) · [Mã băm minh chứng ban đầu](SHA256-minh-chung-ban-dau.json).
- [Danh mục ảnh, chú thích và kết quả theo từng yêu cầu](Danh-muc-minh-chung.md).

[Bảng đối chiếu theo ca](../Bang-doi-chieu.md) · [Kịch bản demo](../Demo.md).
""")
    previous_review = original("Ra-soat.md").split("\n", 1)[1].strip()
    previous_review = re.sub(r"^## ", "### ", previous_review, flags=re.M)
    write(CATALOG / "Ra-soat.md", f"""# Rà soát hồ sơ bảo trì

## Kiểm chứng bổ sung

- Lỗi tạo bài được tái hiện trên database sạch có đủ migration V1–V5. Script schema bổ sung thuộc cấu hình cục bộ sẵn có của dự án. {method_note} [Đối chứng môi trường]({FOLD}/README.md#đối-chứng-môi-trường).
- Cherry-pick theo thứ tự HT01, HT02 rồi HT03. Các thay đổi chung ở controller, repository và service tự hợp nhất. `git diff --check` sạch. Commit tích hợp chứa 10 đường dẫn mã nguồn của ba yêu cầu. [Hồ sơ Git]({FOLD}/Git-tich-hop.txt).
- Rà đủ 14 ảnh gốc ở kích thước 1440 × 960. HT01 có ảnh lọc đúng một bài và trạng thái rỗng. HT02 có ảnh từng đợt, ảnh thông báo lỗi và nút thử lại. Số lượng ngoài khung nhìn của ảnh lấy từ đếm thẻ và API. HT03 có ảnh trước thao tác, sau thao tác, sau tải lại và khi lỗi mạng. Tổng 44 tệp minh chứng đợt đầu có SHA-256 giữ nguyên. [Danh sách mã băm]({FOLD}/SHA256-minh-chung-ban-dau.json).
- Ba patch gốc khớp các commit tương ứng và qua kiểm tra áp dụng trên `959cecc`. Liên kết tương đối trỏ đến đúng tệp. Kết quả HTTP và chú thích được đối chiếu theo từng ca. [Kiểm tra patch]({FOLD}/Kiem-tra-patch.txt) · [Bảng đối chiếu](Bang-doi-chieu.md).

## Phạm vi còn lại

Phép đo hiệu năng dùng loopback trên một máy và bộ dữ liệu 23 bài công khai. Chưa đo tải đồng thời hoặc thời gian vẽ giao diện. Cloudinary thật, xác thực trực tiếp qua Google, tìm kiếm ngữ nghĩa và chạy mô hình nằm ngoài lượt kiểm chứng này. [Số đo HT02]({FOLD}/Hieu-nang-HT02.md).

Hai điểm cấu hình cần theo dõi riêng. Hướng dẫn PostgreSQL trỏ đến `semantic-search/docs/run-local-embedding.md`, một đường dẫn không có trong commit gốc. Script `infra/postgres/tests/run-blog-api.ps1` hiện provision role rồi chạy Maven trên image PostgreSQL thường, thiếu bước thiết lập schema bổ sung. Lượt đối chứng dùng hướng dẫn triển khai pgvector và file SQL đã có. Mã nguồn hai thành phần trên giữ nguyên.

Vite cảnh báo có chunk trên 500 kB sau khi thu gọn mã trên cả năm phiên bản. Các bản build vẫn thành công. [Log build tích hợp]({FOLD}/Tich-hop/Trich-log.txt).

## Ghi nhận đợt đầu

Các nhận xét dưới đây mô tả lượt kiểm thử ban đầu, trước khi thiết lập lại môi trường và tích hợp nhánh.

{previous_review}
""")
    inventory()


if __name__ == "__main__":
    main()

