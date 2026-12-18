# Cấu hình runtime

Dùng [.env.example](../.env.example) làm danh mục biến. Job đọc trực tiếp môi trường tiến trình. Tách DEV và PRODUCTION bằng bộ biến riêng, cấp PG_PW qua secret.

- Kết nối PostgreSQL và đường dẫn ingest nằm trong `src/settings/`.
- Cấu hình feature nằm trong `src/features/engineering/config/`. Phải tạo cửa sổ 3 tháng.
- Tham số XGBoost và số bag nằm trong `src/modeling/config/model_config.py`.
- Airflow đọc các biến trong `dags/runtime_config.py` và từng DAG. Đặt CHURN_AS_OF và CHURN_TRAIN_MONTHS trong Airflow Variables. Cấp PG_*, LOGS_DIR và cấu hình feature cho pod tương ứng.
