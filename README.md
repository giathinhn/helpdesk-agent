# Mực Mây · Helpdesk Agent

**Lab Buổi 1** — Mực Mây là một tiệm văn phòng phẩm trực tuyến hư cấu, chuyên bán sổ tay, bút và phụ kiện đọc sách. Mọi mã đơn, số điện thoại và số lượng hàng trong bài đều là dữ liệu giả.

## Năm loại yêu cầu thường gặp

| Yêu cầu | Ví dụ khách gửi | Ý định |
| --- | --- | --- |
| Tra trạng thái đơn hàng | “Đơn MM1001 của mình giao đến đâu rồi?” | `order_status` |
| Kiểm tra tồn kho | “Sổ tay ST01 còn hàng không?” | `stock` |
| Đổi địa chỉ giao hàng | “Mình muốn đổi địa chỉ nhận đơn MM1002.” | `change_address` |
| Hủy đơn | “Shop hủy giúp mình đơn MM1003 được không?” | `cancel_order` |
| Đổi hoặc trả sản phẩm | “Bút mình nhận bị tắc mực, đổi lại được không?” | `return_exchange` |

Trong Buổi 1, agent chỉ đọc thông tin đơn hàng và tồn kho. Với yêu cầu thay đổi đơn hoặc đổi trả, agent hướng dẫn khách liên hệ nhân viên. Câu hỏi ngoài năm nhóm trên được gắn nhãn `other`.

## Cài đặt

Dùng Python 3.10 trở lên. Chạy các lệnh sau trong thư mục gốc của repo.

```shell
python -m venv .venv
# PowerShell
.venv\Scripts\Activate.ps1
# macOS hoặc Linux
# source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

## Phân loại ý định

Hàm `classify` nhận JSON từ mô hình và kiểm tra bằng [schema Pydantic](helpdesk/schema.py). Ví dụ với “Đơn MM1001, số 0900 000 001 giao đến đâu rồi?”.

```json
{"intent": "order_status", "order_id": "MM1001", "phone": "0900000001"}
```

Mã đơn có dạng `MM` kèm bốn chữ số. Số điện thoại được lưu dạng chuỗi để giữ số 0 đầu. Trường `order_id` hoặc `phone` bị thiếu có giá trị `null`.

## Hai tool chỉ đọc

| Tool | Nguồn dữ liệu | Kết quả |
| --- | --- | --- |
| `track_order(order_id, phone=None)` | [orders.json](data/orders.json) | Trạng thái đơn, mã sản phẩm, tên và số lượng đã mua. Nếu khách cung cấp số điện thoại, tool đối chiếu trước khi trả kết quả. |
| `check_stock(sku)` | [inventory.json](data/inventory.json) | Số lượng còn bán. `available = 0` nghĩa là hết hàng. Mã không tồn tại sẽ trả về lỗi. |

Mỗi đơn mẫu có một loại sản phẩm. Số lượng đã mua trong đơn khác với số lượng còn bán trong kho. Khi khách muốn mua lại món cũ, agent có thể lấy mã sản phẩm từ đơn rồi tra kho.
