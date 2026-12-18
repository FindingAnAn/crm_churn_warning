# Luồng dữ liệu

```mermaid
flowchart TD
    A[ZIP theo nguồn] --> B[Ingest và kiểm tra schema]
    B --> C[PostgreSQL public]
    C --> D[Feature 3 tháng đến T]
    C --> E[Số đơn từ T−1 đến T+2]
    F[label.label_YYMM của T+1 và T+2] --> G[Nhãn thực theo khách]
    G --> H[Train]
    E --> H
    D --> H
    G --> I[Validation theo thời gian]
    D --> I
    H --> J[Bagging XGBoost]
    J --> I
    I --> K{Đạt tiêu chí?}
    K -->|Có| L[Chấm điểm snapshot mới nhất]
    K -->|Không| M[Dừng trước bước xuất]
    L --> N[data_static.churn_risk_predictions]
```

[Quy tắc gán nhãn](../models/model_card.md) và [cấu hình chạy](../../config/README.md).
