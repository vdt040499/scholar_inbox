# Scholar Inbox Demo — Tổng quan Pipeline & Kiến trúc

Tài liệu này mô tả toàn bộ hệ thống: từ pipeline offline (train model gốc) đến demo
live (crawl hàng đêm + API + UI). Dùng để làm input cho việc vẽ sơ đồ kiến trúc.

## 1. Bức tranh tổng thể

Hệ thống có **hai phần tách biệt**, nối với nhau qua đúng một cầu nối (frozen PCA):

```
┌─────────────────────────────┐        ┌──────────────────────────────────────┐
│   OFFLINE PIPELINE (v2)      │        │           LIVE DEMO                    │
│   dữ liệu lịch sử, 1 lần      │  PCA   │   chạy hàng đêm, phục vụ UI            │
│   chạy, kết quả cố định      │ ──────▶│                                        │
└─────────────────────────────┘  bridge └──────────────────────────────────────┘
```

- **Offline pipeline** (`pipeline/01-04`): chọn 100 user, crawl 18.455 paper cũ,
  embed, train ra 100 model `LogisticRegression` — đây là dữ liệu/model "gốc",
  không bao giờ bị ghi đè.
- **Cầu nối** (`pipeline/05_persist_pca.py`): tái tạo và lưu lại đối tượng PCA đã
  fit trên bộ dữ liệu gốc, để demo live có thể nhúng paper mới vào **đúng** không
  gian vector 256 chiều mà 100 model kia hiểu được.
- **Live demo** (`server/` + `frontend/`): mỗi đêm crawl paper arXiv mới, chấm điểm
  theo model của từng user, cho phép user rate (thumbs up/down) và tự động retrain
  vào lần chạy đêm kế tiếp.

## 2. Sơ đồ luồng dữ liệu (Mermaid)

```mermaid
flowchart TB
    subgraph OFFLINE["OFFLINE PIPELINE — data/v2, models/ (bất biến)"]
        direction TB
        A["01_split_data.py<br/>chọn 100 user + train/test split"] --> B["02_crawl_papers.py<br/>crawl title+abstract từ arXiv"]
        B --> C["03_embedding_papers.py<br/>GTE-Large 1024d → PCA → 256d"]
        C --> D["04_train_data.py<br/>train 1 LogisticRegression / user"]
        D --> E[("models/user_{id}.pkl<br/>~200 model gốc")]
        C --> F[("data/v2/embeddings_256.npy<br/>18.455 paper cũ")]
    end

    subgraph BRIDGE["CẦU NỐI — chạy 1 lần duy nhất"]
        G["05_persist_pca.py<br/>re-embed 18.455 paper cũ<br/>fit lại PCA + verify khớp F"]
        G --> H[("server/store/pca_256.pkl<br/>PCA object đã đóng băng")]
    end
    F -.verify khớp.-> G

    subgraph NIGHTLY["server/run_nightly.py — trigger thủ công / cron / launchd"]
        direction TB
        I["Crawl arXiv 24h qua<br/>cs.CL, cs.CV, cs.LG, cs.AI, cs.RO"] --> J["Embed bằng GTE-Large<br/>+ pca.transform() (không fit lại)"]
        J --> K[("server/store/embeddings/<br/>pool paper mới, tăng dần")]
        L["Đọc rating chưa xử lý<br/>từ SQLite (ratings)"] --> M["Retrain user liên quan<br/>(dùng lại build_training_data\ncủa 04_train_data.py)"]
        M --> N[("server/store/models/<br/>model đã retrain")]
        K --> O["Chấm điểm toàn bộ user<br/>cho paper crawl hôm nay"]
        E -. fallback nếu chưa retrain .-> O
        N --> O
        O --> P[("SQLite: digest_items<br/>top-30 / user / ngày")]
    end
    H --> J

    subgraph SERVE["server/api — FastAPI"]
        Q["GET /api/users"]
        R["GET /api/users/{id}/digest"]
        S["POST /api/ratings"]
        T["GET /api/health"]
    end
    P --> R
    Q --> UI
    R --> UI
    T --> UI

    subgraph UI["frontend — React + Vite + Tailwind"]
        U["UserSwitcher + DatePicker"]
        V["DigestList → PaperCard<br/>(score badge, abstract, link arXiv)"]
        W["RatingButtons<br/>thumbs up/down"]
    end
    U --> V --> W
    W -- "POST rating (queued)" --> S
    S -. "ratings chờ xử lý" .-> L
```

## 3. Các thành phần chính

| Thành phần | File/thư mục | Vai trò |
|---|---|---|
| Chọn user & split data | `pipeline/01_split_data.py` | Chọn 100 user đủ điều kiện, chia train/test theo thời gian |
| Crawl metadata | `pipeline/02_crawl_papers.py` | Lấy title/abstract từ arXiv theo danh sách id cố định |
| Embedding + PCA | `pipeline/03_embedding_papers.py` | GTE-Large (1024d) → PCA (256d), **không lưu lại object PCA** |
| Train model | `pipeline/04_train_data.py` | 1 `LogisticRegression`/user, weighted BCE (pos/neg/random-neg) |
| Đóng băng PCA | `pipeline/05_persist_pca.py` | Tái tạo + verify + lưu object PCA cho demo live dùng lại |
| Nightly job | `server/run_nightly.py` | Crawl → embed → ingest rating → retrain → chấm điểm → build digest |
| Data store | `server/db.py`, `server/store/` | SQLite (`papers`, `ratings`, `digest_items`, `run_log`) + `.npy` pool embedding sống |
| API | `server/api/` (FastAPI) | Chỉ đọc dữ liệu đã tính sẵn, không chấm điểm real-time |
| UI | `frontend/` (React+Vite+Tailwind) | Digest hàng ngày dạng card, rate thumbs up/down, chuyển user/ngày |

## 4. Vòng lặp phản hồi (feedback loop)

```
User rate paper trên UI
      │
      ▼
POST /api/ratings  →  lưu vào SQLite (ratings.processed_at = NULL)
      │
      ▼
Lần chạy server/run_nightly.py kế tiếp:
  - đọc rating chưa xử lý
  - retrain model của đúng user đó
  - digest hôm sau phản ánh sở thích mới
```

Rate xong **không** retrain ngay lập tức — đây là lựa chọn thiết kế có chủ đích
(demo dùng batch retrain hàng đêm thay vì active learning real-time như bản thật
của Scholar Inbox), UI báo rõ "reflected in tomorrow's digest".

## 5. Vì sao cần bước "đóng băng PCA" (pipeline/05)

`pipeline/03` chỉ lưu **kết quả** PCA (`embeddings_256.npy`), không lưu object
PCA hay vector 1024 chiều gốc. Model đã train lại phụ thuộc vào đúng không gian
256 chiều đó. Muốn paper mới vào chung không gian này, `pipeline/05` phải re-embed
lại 18.455 paper cũ để tái tạo object PCA, verify khớp với dữ liệu đã lưu, rồi
đóng băng lại (`server/store/pca_256.pkl`) — chỉ chạy **một lần duy nhất**.
