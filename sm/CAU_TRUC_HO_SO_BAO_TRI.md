# Cấu trúc hồ sơ bảo trì phần mềm SoulSpace

## 1. Nguyên tắc tổ chức

- Mỗi loại bảo trì có một thư mục hồ sơ riêng, lưu bên ngoài thư mục mã nguồn SoulSpace.
- Mỗi yêu cầu bảo trì có hồ sơ độc lập, gồm báo cáo, minh chứng trước và sau bảo trì, kiểm thử và thay đổi mã nguồn.
- Sử dụng thống nhất tên thư mục và tên tệp giữa các loại bảo trì để thuận tiện tổng hợp báo cáo nhóm.
- Không lưu mật khẩu, token hoặc thông tin cá nhân trong minh chứng.

## 2. Loại 4 – Bảo trì dự phòng (Preventive Maintenance)

Đường dẫn lưu trữ theo cấu trúc đã trao đổi:

```text
D:\study\năm 4 kì 1\nghiệp vụ\Preventive_Maintenance\
```

### 2.1. Cấu trúc thư mục

```text
Preventive_Maintenance/
├── Summary.md
├── Bang-doi-chieu.md
├── Ra-soat.md
├── PR01/
│   ├── Report.md
│   ├── Before/
│   │   ├── Images/
│   │   ├── Logs/
│   │   └── Tests/
│   ├── After/
│   │   ├── Images/
│   │   ├── Logs/
│   │   └── Tests/
│   └── Changes/
│       ├── Phan-tich.md
│       ├── Revision.txt
│       └── PR01.patch
└── PR02/
    ├── Report.md
    ├── Before/
    │   ├── Images/
    │   ├── Logs/
    │   └── Tests/
    ├── After/
    │   ├── Images/
    │   ├── Logs/
    │   └── Tests/
    └── Changes/
        ├── Phan-tich.md
        ├── Revision.txt
        └── PR02.patch
```

### 2.2. Các yêu cầu bảo trì

| Mã | Nội dung |
| --- | --- |
| PR01 | Chuẩn hóa kiểm tra dữ liệu bài viết và hình ảnh. |
| PR02 | Chuẩn hóa cơ chế kiểm tra quyền truy cập bài viết. |

### 2.3. Quản lý mã nguồn

| Thành phần | Thông tin đã trao đổi |
| --- | --- |
| Nhánh gốc | `master` |
| Nhánh bảo trì | `codex/preventive-pr01-pr02` |
| Commit PR01 | `b799613` |
| Commit PR02 | `ed2f69c` |

Nhánh GitHub: [codex/preventive-pr01-pr02](https://github.com/Ngocanhjr/SoulSpace/tree/codex/preventive-pr01-pr02).

## 3. Loại 3 – Bảo trì hoàn thiện (Perfective Maintenance)

Áp dụng cấu trúc của Loại 4 cho ba yêu cầu HT01, HT02 và HT03. Đây là cấu trúc đề xuất, không phải xác nhận các thư mục hoặc minh chứng đã được tạo.

### 3.1. Cấu trúc thư mục

```text
Perfective_Maintenance/
├── QUY_TRINH_BAO_TRI.md
├── Summary.md
├── Bang-doi-chieu.md
├── Ra-soat.md
├── HT01/
│   ├── Report.md
│   ├── Before/
│   │   ├── Images/
│   │   ├── Logs/
│   │   └── Tests/
│   ├── After/
│   │   ├── Images/
│   │   ├── Logs/
│   │   └── Tests/
│   └── Changes/
│       ├── Phan-tich.md
│       ├── Revision.txt
│       └── HT01.patch
├── HT02/
│   ├── Report.md
│   ├── Before/
│   │   ├── Images/
│   │   ├── Logs/
│   │   └── Tests/
│   ├── After/
│   │   ├── Images/
│   │   ├── Logs/
│   │   └── Tests/
│   └── Changes/
│       ├── Phan-tich.md
│       ├── Revision.txt
│       └── HT02.patch
└── HT03/
    ├── Report.md
    ├── Before/
    │   ├── Images/
    │   ├── Logs/
    │   └── Tests/
    ├── After/
    │   ├── Images/
    │   ├── Logs/
    │   └── Tests/
    └── Changes/
        ├── Phan-tich.md
        ├── Revision.txt
        └── HT03.patch
```

### 3.2. Các yêu cầu bảo trì

| Mã | Nội dung |
| --- | --- |
| HT01 | Tìm kiếm và lọc bài viết cá nhân. |
| HT02 | Phân trang bảng tin và tải thêm. |
| HT03 | Đánh dấu tất cả thông báo đã đọc. |

## 4. Ý nghĩa các thư mục và tệp

| Thành phần | Nội dung |
| --- | --- |
| `QUY_TRINH_BAO_TRI.md` | Quy trình thực hiện bảo trì theo từng bước. |
| `Summary.md` | Tổng hợp toàn bộ quá trình bảo trì. |
| `Bang-doi-chieu.md` | Đối chiếu yêu cầu, thay đổi, minh chứng và kết quả kiểm thử. |
| `Ra-soat.md` | Rà soát tính đầy đủ và chính xác của hồ sơ. |
| `Report.md` | Báo cáo chi tiết từng yêu cầu bảo trì. |
| `Before/` | Minh chứng trước bảo trì. |
| `After/` | Minh chứng sau bảo trì. |
| `Images/` | Ảnh chụp giao diện và minh chứng. |
| `Logs/` | Nhật ký, kết quả API và thông tin môi trường. |
| `Tests/` | Ca kiểm thử và kết quả kiểm thử. |
| `Changes/` | Hồ sơ thay đổi mã nguồn. |
| `Phan-tich.md` | Phân tích thay đổi và tác động. |
| `Revision.txt` | Thông tin phiên bản Git trước và sau bảo trì. |
| `*.patch` | Nội dung mã nguồn đã thay đổi theo từng yêu cầu. |

## 5. Cách sử dụng hồ sơ

1. Lưu phiên bản gốc và thu thập minh chứng vào `Before/` trước khi sửa mã nguồn.
2. Phân tích tác động, đặc tả, thiết kế và chuẩn bị ca kiểm thử trước khi cài đặt.
3. Thực hiện từng yêu cầu trên nhánh Git riêng của loại bảo trì; lưu thông tin phiên bản và bản thay đổi vào `Changes/`.
4. Kiểm thử và thu thập minh chứng vào `After/` bằng kịch bản và dữ liệu có thể đối chiếu với hiện trạng ban đầu.
5. Cập nhật `Report.md` của từng yêu cầu, sau đó hoàn thiện các tệp tổng hợp ở thư mục gốc.

Lưu ý: Đây là sơ đồ tổ chức hồ sơ theo nội dung đã trao đổi, không phải danh sách kiểm kê toàn bộ tệp thực tế trên máy. Các thư mục của Loại 3 được triển khai đầy đủ trong sơ đồ thay vì ghi tắt như cấu trúc trước đó. Tệp này không thay thế quy trình bảo trì hoặc năm tài liệu đồ án cần nộp.
