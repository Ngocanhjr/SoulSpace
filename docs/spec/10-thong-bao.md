# Thông báo tương tác trong ứng dụng

Chốt ngày 12/11/2026. SQL thông báo được gộp vào V1–V4 trước lần chạy migration đầu tiên. Backend cung cấp hai API bên
dưới và frontend hiển thị thông báo trong thanh điều hướng.

## Phạm vi và người nhận

Một bảng notifications dùng chung cho mọi user. Không tạo bảng riêng cho từng tài khoản. Mỗi hàng là một thông báo gửi một người nhận.

| type | Khi nào tạo? | Người nhận | comment_id |
| --- | --- | --- | --- |
| BLOG_LIKE | Thực sự thêm hàng blog_likes | Tác giả bài | NULL |
| COMMENT_LIKE | Thực sự thêm hàng comment_likes | Tác giả bình luận | Bình luận được thích |
| BLOG_SHARE | Thực sự thêm hàng blog_shares | Tác giả bài | NULL |
| BLOG_COMMENT | Thêm bình luận hoặc reply đang hoạt động | Tác giả bài | Bình luận/reply mới |
| COMMENT_REPLY | Thêm reply có tác giả cha khác chủ bài | Tác giả bình luận cha | Reply mới |

Luôn bỏ qua recipient = actor và tác giả NULL. Không tạo thông báo khi INSERT placeholder đã deleted_at. Nếu chủ bài đồng thời là tác giả comment cha, chỉ tạo BLOG_COMMENT cho người đó. Ví dụ A đăng bài, B bình luận, C trả lời B: A nhận BLOG_COMMENT, B nhận COMMENT_REPLY. A trả lời B: chỉ B nhận COMMENT_REPLY. B trả lời comment của chính B: chỉ A nhận BLOG_COMMENT.

Không báo khi sửa/xóa comment, unlike hoặc unshare. Đây là lịch sử tương tác: unlike/unshare không xóa thông báo. Like/share lại cùng đối tượng không tạo thêm, không đổi created_at và không đặt lại read_at. Bình luận mới có ID mới nên vẫn sinh thông báo mới. Chưa bổ sung push, email, websocket, tùy chọn đăng ký hoặc gộp nhiều người thành một thông báo.

## Dữ liệu và ràng buộc

| Cột | Kiểu | Ý nghĩa |
| --- | --- | --- |
| id | UUID PK; DEFAULT gọi hàm `uuid_v7()` tại database | UUID v7 do PostgreSQL sinh khi trigger tạo thông báo. |
| recipient_id | UUID NOT NULL FK users | Người nhận |
| actor_id | UUID NOT NULL FK users | Người thao tác |
| blog_id | UUID NOT NULL FK blogs | Bài chứa tương tác |
| comment_id | UUID nullable | Bình luận/ngữ cảnh, FK kép với blog_id |
| type | VARCHAR(20) NOT NULL | Một trong năm giá trị trên |
| created_at | TIMESTAMPTZ NOT NULL DEFAULT now() | Lúc ghi thông báo |
| read_at | TIMESTAMPTZ nullable | NULL = chưa đọc, có giá trị = đã đọc |

Schema V1 định nghĩa 13 bảng/76 cột, gồm bảng liên kết Google theo [tài liệu 11](11-dang-nhap-google.md). CHECK cấm tự thông báo và buộc comment_id NULL cho BLOG_LIKE/BLOG_SHARE, NOT NULL cho ba loại bình luận. UNIQUE NULLS NOT DISTINCT(recipient_id,actor_id,blog_id,type,comment_id) chống trùng kể cả comment_id NULL (PostgreSQL 15+). FK(comment_id,blog_id) tham chiếu comments(id,blog_id), ngăn liên kết comment sai bài.

Xóa vĩnh viễn actor, recipient, blog hoặc comment xóa thông báo liên quan bằng ON DELETE CASCADE. Xóa tài khoản vẫn phải thực hiện quy trình placeholder comment theo 01/03 trước khi xóa user. Soft delete comment không xóa hàng thông báo nhưng API không trả ngữ cảnh comment đã xóa. Không lưu snapshot nội dung hoặc tên/avatar; JOIN dữ liệu hiện tại khi đọc.

V2 thêm 5 index: recipient/time/id cho danh sách mới nhất; partial recipient khi read_at NULL cho unread; blog_id, (comment_id,blog_id) partial và actor_id cho truy vấn/FK cleanup. Unique đã có recipient đứng đầu. Index không tự sắp xếp kết quả; SELECT luôn ghi ORDER BY created_at DESC,id DESC.

![ERD thông báo](assets/erd/thong-bao.svg)

[Flowchart nghiệp vụ dễ đọc](../diagram/v3/11-interaction-notification-business.drawio.png) · [Flowchart nguồn tương tác → trigger → notifications](../diagram/v3/11-interaction-notification.drawio.png). Đây là luồng tạo thông báo; ERD chỉ nối các FK thực tế.

notifications.id dùng UUID v7 để đồng nhất với ID đối tượng do Java sinh mới. Database vẫn chịu trách nhiệm sinh ID thông báo; trigger bỏ qua cột id khi INSERT. V1 đã định nghĩa hàm `uuid_v7()` và đặt DEFAULT tương ứng; cần kiểm chứng migration trên PostgreSQL thật. Không thêm generator Java cho notification trong luồng trigger này. Xem [chính sách sinh UUID](03-postgresql.md#chính-sách-sinh-uuid).

## Trigger và transaction

V3 có create_interaction_notification() dùng TG_TABLE_NAME và NEW để xác định actor/ngữ cảnh, tra tác giả từ database rồi INSERT notifications. Bốn AFTER INSERT row trigger:

- blog_likes_notify trên blog_likes.
- comment_likes_notify trên comment_likes.
- blog_shares_notify trên blog_shares.
- comments_notify trên comments.

Các trigger counter hiện có vẫn hoạt động độc lập. PostgreSQL chạy các trigger cùng loại theo tên; không dựa vào thứ tự counter/notify để tính người nhận. INSERT ON CONFLICT DO NOTHING không thêm hàng thì AFTER row trigger không chạy. Trigger thông báo dùng ON CONFLICT ON CONSTRAINT notifications_interaction_unique DO NOTHING cho relike/reshare.

Cả tương tác, counter và thông báo cùng transaction do service quản lý. Nếu bất kỳ bước nào lỗi, rollback toàn bộ; chỉ báo thành công sau commit. Không gọi dịch vụ mạng hay COMMIT trong trigger. Trigger chỉ ghi thông báo, không thay thế quyền xem/đăng bài của service/procedure.

Giữ thứ tự khóa nghiệp vụ hiện có user → blog → comment. FK tới người nhận có thể phải khóa thêm user sau đó khi xóa tài khoản đồng thời; cần kiểm nhiều connection trên PostgreSQL thật. Service phải rollback/retry toàn transaction với 40P01/40001 theo chính sách retry hiện có, không retry một phần thông báo và không khẳng định đã loại hết deadlock.

V4 thu hồi quyền mặc định trên notifications rồi cấp runtime SELECT, INSERT và UPDATE(read_at); không cho UPDATE người nhận/ngữ cảnh/thời gian tạo hoặc DELETE trực tiếp. INSERT cần thiết vì function dùng quyền caller. Đây là role tin cậy của backend; không cung cấp credential/runtime SQL cho trình duyệt. FK cascade vẫn được database thực hiện khi xóa đối tượng nguồn.

![Luồng trigger thông báo](../diagram/v4/05-interaction-notification.drawio.png)

## API thông báo

Tổng hợp đồng dự kiến 39 route: 35 core + 2 chủ đề + 2 thông báo. Cả hai API yêu cầu session; actor/recipient lấy từ session, không nhận từ request body.

### GET /api/v1/notifications?limit=20&cursor=...

limit mặc định 20, tối đa 50; sai kiểu/phạm vi hoặc cursor không hợp lệ trả 400. Cursor opaque chứa cặp created_at/id đã kiểm định. Truy vấn WHERE recipient_id=:sessionUser, ORDER BY created_at DESC,id DESC, trang sau dùng (created_at,id) < (:time,:id), lấy limit+1 để xác định nextCursor.

Response HTTP 200:

```json
{
  "items": [{
    "id": "uuid",
    "type": "BLOG_LIKE",
    "actor": {"id": "uuid", "fullname": "Tên hiện tại"},
    "blogId": "uuid",
    "commentId": null,
    "createdAt": "2026-11-12T10:00:00Z",
    "readAt": null
  }],
  "nextCursor": null,
  "unreadCount": 1
}
```

List và unreadCount dùng cùng điều kiện quyền: blog public hoặc người nhận hiện là tác giả; thông báo có comment chỉ hiện khi comment chưa xóa. Không gửi text bài/comment đã mất quyền xem. Số chưa đọc tính trên tập hiện được phép xem; giữ read_at của lịch sử ẩn. Có thể thêm avatar qua cơ chế media đã chốt, không xuất credential hoặc entity user. Đọc list/count trong cùng snapshot của một statement hoặc transaction phù hợp để không lệch ngay trong một response.

### PATCH /api/v1/notifications/{id}/read

Cần CSRF; không cần body. UUID sai định dạng trả 400. UPDATE notifications SET read_at=COALESCE(read_at,now()) WHERE id=:id AND recipient_id=:sessionUser, kèm điều kiện quyền ngữ cảnh như GET, RETURNING id,read_at. Không tìm thấy/không sở hữu/không còn quyền xem trả 404; chưa đăng nhập trả 401. Lặp lại giữ timestamp cũ, trả HTTP 200 với id/readAt. Không cho client đặt read_at hoặc đổi về chưa đọc.

## Giao diện và triển khai

Chuông áp sát mép phải ở góc trên và hiển thị số mục chưa đọc sau khi có phiên đăng nhập. Khi rê chuột vào chuông hoặc
bấm mở, bảng từ từ trượt vào màn hình với cạnh phải sát viền màn hình. Khi bảng mở, chuông nằm trong hàng tiêu đề
Notifications và có thể bấm để đóng bảng. Khi mở, frontend tải lại danh sách mới nhất, phân biệt mục chưa đọc và cho tải
tiếp nếu còn trang. Chọn một mục gọi PATCH rồi mở bài viết. Với thông báo về bình luận, trang bài viết mở hộp thoại,
cuộn đến bình luận tương ứng và tô nền để người dùng dễ nhận ra. Lần tải sau lấy lại `read_at` đã lưu trong database.

Backend lấy người nhận từ phiên đăng nhập và dùng một điều kiện quyền chung cho danh sách, số chưa đọc và thao tác đánh
dấu. Danh sách và số chưa đọc dùng chung snapshot trong transaction `REPEATABLE READ`. PATCH dùng CSRF có sẵn của ứng
dụng. Seed tương tác tự sinh thông báo qua trigger, không seed notification trùng bằng tay.

## Kiểm chứng

[notifications.sql](../../infra/postgres/tests/notifications.sql) kiểm người nhận, tự like, comment/share/reply, chống trùng, đã đọc, rollback, quyền cột và cascade. Đã chạy V1–V5, bốn suite SQL và kiểm phạm vi deferred constraint trên PostgreSQL WASM 17.5 ngày 12/11/2026.

Ngày 21/11/2026, 18/18 ca `BlogApiTests` đạt trên PostgreSQL Docker 17.11 tách biệt. Ca thông báo kiểm luồng like đến
API, phân trang, xác thực, CSRF, đánh dấu lặp và lọc bài riêng tư hoặc bình luận đã xóa. Trình duyệt local đã mở được
thông báo like và bình luận, giảm số chưa đọc, điều hướng đúng đích và hiển thị chuông sát mép phải ở kích thước desktop
và 320 px. Các trường hợp chạy trên môi trường triển khai và xóa actor/recipient đồng thời tương tác nằm
trong [06 nghiệm thu](06-nghiem-thu.md).
