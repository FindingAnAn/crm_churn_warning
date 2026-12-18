# Churn PU

## Nhãn theo khách và thời điểm

Chỉ lấy khách có `item_count > 0` tại T. Feature chốt cuối T. Trong hai bảng `label.label_YYMM` của T+1 và T+2, mỗi khách có tối đa một dòng mỗi tháng, nhãn 0 hoặc 1. Bảng thiếu, rỗng, khóa trùng hoặc nhãn sai làm dừng job.

| Thứ tự xét | Nguồn | Điều kiện | y train |
|---|---|---|---|
| 1 | confirmed | Có ít nhất một nhãn 1 | 1 |
| 2 | negative | Có nhãn 0 và không có nhãn 1 | 0 |
| 3 | order_drop | Chưa có nhãn và giảm đơn dưới ngưỡng | 1 |
| 4 | unlabeled | Các khách còn lại | 0 |

Đặt M = T+2. Tính tổng `public.cas_customer.item_count` theo khách và tháng. Quy tắc là **6 × đơn M < đơn M−1 + đơn M−2 + đơn M−3**. Với ba tháng trước cùng 10 đơn, 4 đơn đạt điều kiện và 5 đơn không đạt. Nếu thiếu dòng của khách ở một trong bốn tháng, không suy ra nhãn 1. Dòng có 0 đơn là quan sát hợp lệ. Không dùng số đơn sau T làm feature.

## Chia mẫu theo thời gian

Ví dụ tháng chốt 12/2026, một cửa sổ train.

| Tập | Tháng feature | Tháng nhãn |
|---|---|---|
| Train | 06–08/2026 | 09–10/2026 |
| Validation | 08–10/2026 | 11–12/2026 |
| Chấm điểm | 10–12/2026 | Dự báo 01–02/2027 |

Với nhiều cửa sổ train, lùi T từng tháng. Validation chỉ dùng khách có nhãn thực. Mô hình chọn ngưỡng tối đa F0.5 trên validation, vì vậy đây không phải kết quả kiểm định độc lập. Khách được CSKH tiếp cận có thể khác toàn bộ khách active.

## Huấn luyện

Bagging PU kết hợp nhãn âm thật và nhãn dương suy ra. Mỗi XGBoost dùng toàn bộ nhóm 1 và số dòng 0 bằng số dòng 1. Xáo trộn nhóm 0, lấy lần lượt theo vòng để mỗi khách chưa có nhãn được dùng ít nhất một lần. Tối thiểu 10 model, tăng số model khi cần phủ hết nhóm 0. Không nhân bản dữ liệu trên đĩa.

Điểm trung bình của các model dùng để xếp hạng. Cột lưu trữ `churn_probability` chưa được hiệu chỉnh xác suất theo tỷ lệ churn thực tế. Giảm đơn có thể do mùa vụ. Cần đối chiếu nhãn sau đó trước khi kết luận hiệu quả.

Khi xuất cảnh báo, dùng ngưỡng cao hơn giữa ngưỡng validation và phân vị 90% của điểm hiện tại. Nếu nhiều khách đồng điểm, tỷ lệ được chọn có thể vượt 10%.

## Đánh giá danh sách gọi

F0.5 ưu tiên precision để hạn chế cuộc gọi sai đối tượng. PR-AUC được tính bằng Average Precision trên toàn bộ thứ hạng có nhãn. Hai mức sàn cấu hình là 0,10 và 0,05, cần hiệu chỉnh theo tỷ lệ churn và chi phí liên hệ. Sau khi qua cả hai, F0.5 phải tăng hơn 0,000001 so với lần được duyệt trước cùng phiên bản nếu đã có.

Đánh giá chiến dịch riêng bằng số liên hệ, tỷ lệ giữ chân và chi phí mỗi khách giữ được. Chỉ số validation không đo tác động của cuộc gọi.
