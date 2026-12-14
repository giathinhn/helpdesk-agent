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
