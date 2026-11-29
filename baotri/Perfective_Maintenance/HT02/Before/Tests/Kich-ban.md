# Kịch bản HT02

- Đăng nhập bằng A và vào Home với 23 bài công khai cùng thời điểm tạo. Bấm `Load more` nếu có. Đếm thẻ sau mỗi lần và chụp phần cuối danh sách.
- Gọi `GET /api/v1/soulspaces?limit=10`. Dùng cursor trả về để yêu cầu tiếp. Đối chiếu thứ tự UUID, số bài riêng tư và số UUID trùng. Kiểm tra API dạng mảng và hồ sơ công khai B.
- Tại PostgreSQL demo, lần lượt giảm bộ dữ liệu công khai còn 20 và 0 bài, kiểm tra điểm kết thúc rồi khôi phục 23 bài. Gọi thêm với giới hạn và cursor sai.
- Ngắt request chứa cursor tại Chromium. Gọi hai lượt bấm trong cùng tác vụ JavaScript và kiểm tra số request, số bài giữ lại và thông báo lỗi. Bỏ chặn rồi tải lại lượt đó.
- Kiểm tra đăng nhập, hồ sơ, thích, bình luận và đăng lại trên bài nạp trước. Gọi tạo bài riêng để ghi tình trạng hồi quy.

Xem kết quả [bản gốc](Ket-qua.json) và [sau bảo trì](../../After/Tests/Ket-qua.json).

