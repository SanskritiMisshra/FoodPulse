# FoodPulse — Official Data Source & Licensing Record

| Attribute | Value | Provenance / Verification Status |
|---|---|---|
| **Dataset Title** | Restaurant & Food Delivery Relational Database (Juice Corner) | Publisher-stated / Kaggle API |
| **Publisher** | `thesohanur` (Md. Sohanur Rahman) | Publisher-stated / Kaggle API |
| **Official URL** | https://www.kaggle.com/datasets/thesohanur/restaurant-and-food-delivery-relational-database | Official source |
| **Download Date (Local)** | 2026-12-27 | Observed |
| **Download Method** | Kaggle CLI v2.2.6 (official API; no mirrors) | Observed |
| **Local Immutable Archive** | `data/raw/restaurant-food-delivery-database.zip` (`178,122,867` bytes / `169.87 MiB`) | Observed (Git-ignored) |
| **Archive SHA-256** | `0e4bb5b70626f82656b59f234b5c932757c455de0e08c73e3bcd6a326d417224` | Observed |
| **Extracted Directory** | `data/raw/extracted/dataset/` (46 files; `1,279,572,272` bytes / `1.280 GB` decimal) | Observed (Git-ignored, untouched) |
| **License** | **Creative Commons Attribution 4.0 International (CC BY 4.0)** | Kaggle API-reported; manual webpage confirmation by project owner recommended |
| **Dataset Version** | Not explicitly returned by CLI download summary | **Unverified** — confirm version number on Kaggle webpage |
| **Data Realism Caveat** | Simulated / synthetic operational OLTP dataset representing a single 3-branch Dhaka brand (**Juice Corner BD**, currency BDT `৳`). **Not** real Zomato, Swiggy, or real-world restaurant performance. | Verified finding & publisher-stated |
| **Privacy & PII Status** | Contains simulated personal/security fields (`customers.name/phone/email/password_hash`, `users.*`, `customer_addresses.*`, `orders.recipient_*`, `auth_tokens`, `otp_verifications`, `password_resets`). Excluded/masked in all audit reports and excluded from the proposed analytics warehouse. | Verified finding |

### Attribution Notice (CC BY 4.0)
> thesohanur. (2026). *Restaurant & Food Delivery Relational Database*. Kaggle Dataset. https://www.kaggle.com/datasets/thesohanur/restaurant-and-food-delivery-relational-database
