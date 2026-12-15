# Helpdesk Agent

**Lab Buổi 1** — Helpdesk Agent là trợ lý chăm sóc khách hàng của một cửa hàng văn phòng phẩm trực tuyến hư cấu chuyên bán sổ tay, bút và phụ kiện đọc sách. Mọi mã đơn, số điện thoại và số lượng hàng trong bài đều là dữ liệu giả.

[Mở giao diện web](#giao-diện-web) · [Ba câu hỏi đã chạy với Qwen-27B](runs/buoi1.txt) · [Vòng lặp](helpdesk/agent.py) · [Kiểm thử](tests/)

## Năm loại yêu cầu thường gặp

| Yêu cầu | Ví dụ khách gửi | Ý định |
| --- | --- | --- |
| Tra đơn hàng | “Đơn MM1001 giao đến đâu rồi?”, “Tôi có bao nhiêu đơn hàng?” hoặc “Liệt kê các đơn đang giao” | `order_status`, `order_count`, `order_list` |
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
.\.venv\Scripts\Activate.ps1
# macOS hoặc Linux
# source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

## Giao diện web

Sau khi cài đặt, trên Windows bạn có thể nhấp đúp [run-ui.cmd](run-ui.cmd). Hoặc chạy lệnh sau từ thư mục gốc để mở trình duyệt.

```shell
python -X utf8 -m helpdesk --ui --open
```

Giao diện chạy cục bộ ở [127.0.0.1:8765](http://127.0.0.1:8765/). Giữ cửa sổ lệnh mở khi dùng và nhấn Ctrl+C để dừng. Nếu cổng đang bận, thêm `--port 8766`. Chạy với `--ui --offline` để tắt hẳn kết nối FIT-AI.

Giao diện chọn **FIT-AI · Qwen-27B** khi tìm thấy khóa trong môi trường hoặc tệp `.env`. Nếu thiếu khóa, giao diện dùng **Mô phỏng offline**. Chọn chế độ trước khi gửi. Chỉ dùng dữ liệu giả vì ở chế độ FIT-AI, câu hỏi và kết quả tra cứu được gửi đến mô hình.

### Cách kiểm tra agent

1. Trong **Dữ liệu**, tìm mã đơn, số điện thoại hoặc tên sản phẩm. Chọn một dòng để xem JSON và bấm **Điền câu hỏi**. Bạn có thể sửa câu trước khi gửi.
2. Trong **Trò chuyện**, thử câu hỏi mua lại món trong đơn `MM1002` rồi nhấn Enter. Với ngân sách 8 bước, kết quả mong đợi là đơn có sản phẩm `BM03` và kho còn 0.
3. Mở **Nhật ký** hoặc bấm **Xem 3 bước** bên dưới câu trả lời. Kiểm tra ý định, tham số, kết quả của `track_order` và `check_stock`, thời gian và lý do dừng. Dấu tích xác nhận các trường mà tool trả về khớp với bản dữ liệu đã tải. Khi có kết quả tra cứu, agent tạo câu trả lời từ những trường đó.
4. Chọn **1 bước**, bấm **Dùng lại câu hỏi** rồi gửi. Agent sẽ dừng sau lượt tra đơn với lý do `budget`. Thử thêm một số điện thoại sai hoặc mã sản phẩm không tồn tại để kiểm tra cách báo lỗi.

Nút tải lại trong **Dữ liệu** đọc lại hai tệp JSON nếu bạn sửa chúng trên máy. Mỗi lượt chạy có nhật ký riêng. Tổng số lần gọi API và số token bao gồm cả bước phân loại. Nếu API thiếu số liệu cho bất kỳ lần gọi nào, giao diện hiển thị **Chưa rõ**. Chạy offline dùng 0 lần gọi API và 0 token.

### Kiểm thử tự động

Mở **Kiểm thử** rồi bấm **Chạy tất cả**. Tám kịch bản dùng dữ liệu gốc của repo và kiểm tra cụm từ trong câu trả lời, thứ tự gọi tool và lý do dừng. Mở một dòng để xem từng câu hỏi, kết quả mong đợi, câu trả lời thực tế và nhật ký. Nếu bạn đã sửa dữ liệu mẫu, hãy đối chiếu lại kết quả mong đợi trong [checks.js](helpdesk/static/checks.js).

Mặc định bộ kiểm thử chạy offline, độc lập với lựa chọn trong khung chat. Chọn **FIT-AI · dùng hạn mức** để thử Qwen-27B. Các kịch bản chạy tuần tự với 8 bước mỗi lượt, riêng bài kiểm tra giới hạn dùng 1 bước. Nút **Dừng** ngừng chạy sau kịch bản hiện tại. Bộ kiểm thử dùng ngữ cảnh riêng, giữ nguyên cuộc trò chuyện của bạn.

### Đếm đơn theo số điện thoại

| Người gửi | Nội dung |
| --- | --- |
| Khách | Tôi có bao nhiêu đơn hàng? |
| Agent | Bạn cho mình xin số điện thoại đặt hàng để mình đếm số đơn nhé. |
| Khách | 0900 000 001 |
| Agent | Bạn có 1 đơn hàng với số điện thoại này. |

Bạn cũng có thể hỏi trong một lượt, chẳng hạn “Số 0900000001 có mấy đơn?”. Số trên có một đơn gồm hai sổ tay. Agent đếm số đơn theo số điện thoại, nên kết quả là **1**. Với một số chưa từng đặt hàng, agent báo không tìm thấy đơn.

### Thử hội thoại nhiều lượt

Gửi lần lượt các tin nhắn trong từng dòng. Bấm **Chat mới** trước khi chuyển sang dòng tiếp theo.

| Tin nhắn | Kết quả cần thấy |
| --- | --- |
| “Tôi có bao nhiêu đơn đã giao?” → “Số điện thoại đặt hàng của mình là 0900000001” → “Còn đang giao thì sao?” → “Cho tôi xem danh sách” | 0 đơn đã giao, 1 đơn đang giao, danh sách có MM1001 |
| “Đơn MM1001 đang ở đâu?” → “Món đó còn hàng không?” | Đang giao, mua 2 sổ tay. Kho còn 12 sản phẩm ST01 |
| “Kiểm tra hai đơn MM1001 và MM1002” | MM1001 đang giao, MM1002 đã giao |
| “Bút gel xanh còn hàng không?” → “Thế còn sổ tay?” | BG02 còn 8, ST01 còn 12 |
| “ST01 và BM03 còn bao nhiêu?” | ST01 còn 12, BM03 hết hàng |

[Bộ nhớ](helpdesk/context.py) nằm trong từng tab. Agent giữ số điện thoại, trạng thái đang lọc và mã đơn hoặc SKU khi xác định được một mã duy nhất. Mỗi lần tra đều đọc lại dữ liệu. **Chat mới** hoặc tải lại trang sẽ xóa lịch sử và ngữ cảnh của cuộc trò chuyện. CLI xử lý mỗi câu hỏi độc lập.

Mỗi lần đếm hoặc liệt kê hỗ trợ một trạng thái trong các trạng thái đang đóng gói, đang giao, đã giao và đã hủy. Dữ liệu mẫu chưa có ngày đặt hay giờ giao dự kiến. Nếu có nhiều sản phẩm khớp cùng tên, agent hỏi khách chọn mã. Chỉ dùng dữ liệu giả trong lab vì số điện thoại dùng để lọc và đối chiếu, ứng dụng chưa có đăng nhập.

## Chạy từ dòng lệnh

Chế độ `--offline` mô phỏng quyết định của mô hình bằng từ khóa, dùng cùng vòng lặp và hai tool thật trên dữ liệu giả. Chế độ này và các kiểm thử đều chạy được khi không có khóa API.

```shell
python -X utf8 -m helpdesk --offline "Món trong đơn MM1002 còn hàng không?"
python -X utf8 -m helpdesk --offline "Số 0900000001 có mấy đơn?"
```

### Chạy với Qwen-27B trên FIT-AI

Tạo hoặc mở tệp `.env` cùng thư mục với `README.md`. Dán khóa của bạn ngay sau dấu `=` rồi lưu tệp.

```dotenv
FITAI_API_KEY=
```

Ứng dụng tự đọc `.env` mỗi lần chạy. Nếu đã đặt biến môi trường `FITAI_API_KEY` trong Terminal, ứng dụng ưu tiên giá trị đó. Git bỏ qua `.env` vì tệp chứa khóa riêng. Chỉ dùng dữ liệu giả vì câu hỏi và kết quả tra cứu sẽ được gửi đến FIT-AI.

```powershell
python -X utf8 -m helpdesk "Đơn MM1001, số 0900 000 001 giao đến đâu rồi?"
python -X utf8 -m helpdesk --samples --output runs/buoi1.txt
```

Lệnh `--samples` lần lượt chạy ba câu hỏi. Tùy chọn `--output` ghi đè tệp chỉ định sau khi chạy xong. Để thử cả ba câu mà vẫn giữ nguyên bản nộp, dùng `python -X utf8 -m helpdesk --offline --samples`. Tệp `runs/buoi1.txt` lưu lần chạy gốc. Bản nâng cấp có thể diễn đạt câu trả lời khác vì dùng trực tiếp các trường của tool.

## Kết quả Buổi 1

| Câu hỏi | Tool theo thứ tự thực thi | Kết quả đã đối chiếu | Số bước |
| --- | --- | --- | --- |
| Đơn MM1001 giao đến đâu rồi? | `track_order` | Đang giao | 2 |
| Bút gel BG02 còn bao nhiêu? | `check_stock` | Còn 8 cây | 2 |
| Sản phẩm trong đơn MM1002 còn hàng không? | `track_order` → `check_stock` | Bộ 3 thẻ đánh dấu sách BM03 đã hết hàng | 3 |

## Phân loại ý định

Hàm `classify` nhận JSON từ mô hình và kiểm tra bằng [schema Pydantic](helpdesk/schema.py). Với câu hỏi về đơn MM1001 ở trên, kết quả có dạng sau.

```json
{"intent": "order_status", "order_id": "MM1001", "phone": "0900000001"}
```

Mã đơn có dạng `MM` kèm bốn chữ số. Số điện thoại được lưu dạng chuỗi để giữ số 0 đầu. Trường `order_id` hoặc `phone` bị thiếu có giá trị `null`.

## Hai tool chỉ đọc

| Tool | Nguồn dữ liệu | Kết quả |
| --- | --- | --- |
| `track_order(order_id=None, phone=None, *, status=None, list_orders=False)` | [orders.json](data/orders.json) | Có mã đơn thì tra trạng thái, sản phẩm, số lượng và đối chiếu số điện thoại nếu có. Khi chỉ có số điện thoại, có thể đếm hoặc liệt kê mã cùng trạng thái của từng đơn phù hợp. |
| `check_stock(sku=None, *, product=None)` | [inventory.json](data/inventory.json) | Tra theo mã hoặc cụm từ trong tên sản phẩm. `available = 0` nghĩa là hết hàng. Mã không tồn tại sẽ trả về lỗi. |

Mỗi đơn mẫu có một loại sản phẩm. Số lượng đã mua trong đơn khác với số lượng còn bán trong kho. Khi khách muốn mua lại món cũ, agent có thể lấy mã sản phẩm từ đơn rồi tra kho.

## Vòng lặp và điều kiện dừng

Theo demo `s1_03_agent_loop.py` (Buổi 1, trang 63), [vòng lặp](helpdesk/agent.py) cho mô hình chọn tool hoặc trả lời. Ứng dụng kiểm tra tên tool và tham số, chạy tool, rồi gửi kết quả kèm `tool_call_id` cho mô hình ở bước tiếp theo.

- `final` — Hoàn tất câu trả lời. Nếu hỏi mua lại và mô hình dừng sau khi xem đơn, agent dùng SKU vừa nhận để tra kho trong ngân sách còn lại.
- `unverified` — Thiếu dữ liệu tra cứu để xác nhận. `unsupported_filter` — Chưa thể lọc theo điều kiện khách yêu cầu.
- `missing_phone` và `missing_id` — Agent hỏi số điện thoại khi cần đếm đơn hoặc mã đơn khi cần tra trạng thái.
- `budget` — Mặc định có 8 bước sau phân loại. Mỗi lượt gọi mô hình trong vòng lặp tính một bước. Khi đếm, liệt kê, tìm theo tên hoặc tra nhiều mã, agent tự lên thứ tự tra cứu, dùng một bước cho mỗi lần tra và một bước để trả lời. Khi hết bước, agent giữ kết quả đã tra và báo cần nhân viên hỗ trợ.
- `repeat` — Theo `s1_04_stop_conditions.py` (trang 74–75), ứng dụng so sánh tên tool và tham số đã chuẩn hóa. Lần đề xuất thứ ba trong 5 lời gọi gần nhất bị chặn trước khi chạy, kể cả khi có lời gọi khác xen giữa. Agent báo cần nhân viên kiểm tra.

Để thử dừng giữa chừng, giới hạn ngân sách ở một bước. Agent sẽ tra được đơn nhưng chưa kịp tra kho.

```shell
python -X utf8 -m helpdesk --offline --budget 1 "Món trong đơn MM1002 còn hàng không?"
```

Các [kiểm thử vòng lặp](tests/test_agent.py) mô phỏng trường hợp mô hình đòi tra liên tục cùng một đơn, lặp xen kẽ hai tool và tra ba mã sản phẩm khác nhau.

## Hình ảnh

Hình [trợ lý đeo tai nghe](helpdesk/static/assistant.png) được tạo bằng ImageGen. Các biểu tượng 3D trong bảng đơn hàng và tồn kho lấy từ [Microsoft Fluent Emoji](https://github.com/microsoft/fluentui-emoji/tree/1ffb34c752ecf5d402f04cfb4b392c77f57c54bc/assets), theo [giấy phép MIT](helpdesk/static/fluent/LICENSE). Tất cả hình ảnh đều nằm trong repo.
