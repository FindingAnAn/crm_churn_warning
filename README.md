# CRM Churn Warning

Mô hình `churn_pu_20260912` xếp hạng khách hàng có nguy cơ rời bỏ trong hai tháng tới. Một quan sát là một khách có đơn tại tháng chốt T, khóa `cms_code_enc`. Output gồm điểm rủi ro, cờ cảnh báo và lý do cho khách được chọn.

## Luồng chạy

1. `data.ingestion.scanner` đọc ZIP, kiểm tra header, chuyển kiểu và ghi bảng nguồn PostgreSQL cùng nhật ký ingest trong một giao dịch. CSKH/DE cung cấp riêng các bảng `label.label_YYMM`.
2. `features.engineering.cli.generate` tạo snapshot theo tháng. Mô hình đọc `data_window.cus_feature_3m_YYMM_YYMM` từ T−2 đến T. Danh sách feature nằm trong [settings/churn.py](src/settings/churn.py).
3. [Dataset](src/data/preprocessing/training_dataset/dataset.py) ghép hai tháng nhãn sau T, xét giảm đơn cho khách chưa có nhãn và chia theo thời gian.
4. [Trainer](src/modeling/training/trainer.py) huấn luyện các XGBoost trên mẫu cân bằng. [Pipeline](src/pipelines/churn/pipeline.py) đánh giá theo nhãn thật, kiểm tra F0.5 và PR-AUC, so sánh F0.5 với lần được chấp nhận trước đó cùng model code.
5. Model được chấp nhận được lưu tại `CHURN_MODEL_DIR/churn_pu_20260912/date=YYYY-MM-DD/`. Bước xuất thay danh sách hiện hành trong `data_static.churn_risk_predictions`. Nếu bị loại, pipeline dừng trước khi ghi dự đoán.

Xem [quy tắc nhãn và ví dụ theo tháng](docs/models/model_card.md) và [prototype độc lập](notebooks/pipeline.ipynb).

## Cài đặt và kiểm thử

Python từ 3.10. Chạy từ thư mục gốc trong môi trường ảo.

```powershell
python -m pip install -e ".[dev]"
python -m pytest
ruff check src tests scripts dags
```

## Chạy job

Cấp biến môi trường theo [.env.example](.env.example) cho từng môi trường. Chọn tháng đã chốt và đủ nhãn, đặt `CHURN_AS_OF` là ngày đầu tháng. Không ghi mật khẩu vào file mẫu. Kiểm tra tên bảng trước khi chạy job ghi dữ liệu.

```powershell
python scripts/database/check_db_status.py
python scripts/database/init_db_schemas.py
python -m data.ingestion.scanner
python -m features.engineering.cli.generate
python -m pipelines.churn.cli
```

Các lệnh sau bước kiểm tra có ghi DB. Job ingest có thể thay snapshot, job feature tính lại bảng, job model ghi artifact và thay danh sách cảnh báo. EDA chạy riêng qua `python -m data.eda.run_eda`. Các DAG trong `dags/` có lịch riêng. Cần cấu hình Airflow Variables và Secret của pod trước khi bật lịch.

Dữ liệu, cấu hình local, secret, convention và artifact nằm ngoài Git. Chỉ đưa notebook không có dữ liệu thật, output hoặc thông tin kết nối vào repo.
