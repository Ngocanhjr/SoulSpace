# Kế hoạch: ba bộ train chủ đề SoulSpace trên Colab

**Yêu cầu:** ba model đã chọn, mỗi model một Python có `# %%` và một notebook độc lập; hướng dẫn bằng tiếng Việt cho người mới; lưu mọi lần chạy, model cuối và model tốt nhất, hình và dữ liệu đánh giá; có đường dẫn Drive dễ sửa và ví dụ nạp model cho web.

**Thiết kế:** chung quy trình đọc/khôi phục/làm sạch, chia đa nhãn 80/10/10 với seed 42, chọn checkpoint bằng validation macro-F1 ở ngưỡng 0.5, chỉnh ngưỡng trên validation, đánh giá test đúng một lần. TF-IDF chỉ fit train; PhoBERT dùng tách từ; không dùng các cột nhãn nguồn làm đầu vào. Mỗi `.py` chạy độc lập; notebook lấy chính các cell từ `.py`.

**Lưu trữ:** thư mục run có ngày giờ và mã ngẫu nhiên, không ghi đè run cũ. Lưu `last` trước đánh giá và `best` theo validation; fastText giữ các ứng viên epoch độc lập. Model được xuất kèm metadata, ngưỡng, danh sách nhãn, phiên bản thư viện và `predict.py` dùng cho web. Checkpoint hoàn tất được lưu ngay; tắt cưỡng bức runtime vẫn có thể mất phần epoch chưa lưu.

**Biểu đồ:** loss train/validation thật, F1 validation, 15 ma trận 2×2, điểm từng nhãn và heatmap `missing.T @ extra`. Heatmap là số lần nhãn thiếu và nhãn dư cùng xuất hiện; không khẳng định nguyên nhân thay thế duy nhất. fastText không hỗ trợ partial-fit: mỗi điểm trên đường loss là model train độc lập với ngân sách epoch tương ứng, được ghi rõ trên hình và trong notebook.

## Các bước triển khai và kiểm chứng

- [x] Viết kiểm thử lỗi nhãn, khôi phục nội dung, trùng bài, ngưỡng và đếm cặp nhầm; chạy trước khi tạo chương trình để xác nhận test thất bại.
- [x] Tạo các cell dữ liệu, chia tập, đánh giá và xuất model; tạo TF-IDF + Logistic Regression SAGA warm-start, fastText OVA, PhoBERT đa nhãn.
- [x] Sinh ba notebook từ Python, thêm README hướng dẫn chạy và giải thích các file kết quả.
- [x] Chạy unit test, chạy thử train/lưu/nạp trên dữ liệu nhỏ, kiểm tra chia tập và khôi phục trên CSV thật, xem hình kết quả thử.
- [x] Review độc lập, sửa lỗi quan trọng và chạy lại kiểm chứng liên quan.

**Trọng tâm review:** rò rỉ tập test; nhãn cùng xuất hiện bị tính nhầm; checkpoint mất khi chỉ số thấp hoặc có lỗi đánh giá; xuất/nạp dự đoán khác preprocessing lúc train; notebook không chạy độc lập hoặc hướng dẫn loss sai bản chất.

**Giới hạn kiểm chứng:** không train đủ 40k bài/PhoBERT trên GPU local. Kiểm thử model neural bằng cấu hình RoBERTa rất nhỏ, không tải pretrained weights, nếu môi trường cho phép.

**Bằng chứng thực hiện:** smoke test 300 bài tổng hợp đã chạy hết 17 cell cho cả ba model, có train, lưu/nạp best, kiểm tra xác suất round-trip, lưu last và các PNG/CSV/JSON. PhoBERT dùng RoBERTa một lớp tạo tại chỗ và underthesea thật; fastText được kiểm tra thêm với NumPy 2.4.6. CSV thật ở thời điểm kiểm tra có 39.995 bài hợp lệ, không còn #NAME?; cùng seed cho cùng split 31.993 / 4.008 / 3.994 trong ba chương trình và không giao nhau.

**Sau review:** sửa SAGA lặp cùng mẫu bằng RandomState tiến tiếp; ghi checkpoint vào thư mục staging trước khi thay bản cũ; torch>=2.6 và yêu cầu restart khi đổi thư viện đã nạp; pin thư viện inference theo phiên bản thật; fastText dự đoán theo batch để hỗ trợ NumPy 2 và chặn xác suất trong [0,1]. Mỗi lỗi logic quan trọng đã có kiểm thử hồi quy hoặc smoke test thực tế. Bổ sung kiểm thử heatmap toàn 0 không có thang màu số âm.
