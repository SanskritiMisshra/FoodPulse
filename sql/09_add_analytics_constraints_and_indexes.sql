-- ============================================================================
-- FoodPulse Phase 4: Star Schema Foreign Keys, Analytical Indexes & ANALYZE
-- ============================================================================
-- Strictly enforces dimension-to-dimension and fact-to-dimension FKs ONLY.
-- ZERO fact-to-fact Foreign Keys (prevents revenue multiplication in BI).

-- ---------- DIMENSION FOREIGN KEYS ----------
DO $$ BEGIN
    ALTER TABLE analytics.dim_branch
        ADD CONSTRAINT fk_dim_branch_restaurant FOREIGN KEY (restaurant_sk)
        REFERENCES analytics.dim_restaurant (restaurant_sk);
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    ALTER TABLE analytics.dim_product
        ADD CONSTRAINT fk_dim_product_category FOREIGN KEY (category_sk)
        REFERENCES analytics.dim_category (category_sk);
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- ---------- FACT_ORDER FOREIGN KEYS ----------
DO $$ BEGIN ALTER TABLE analytics.fact_order ADD CONSTRAINT fk_fo_placed_date FOREIGN KEY (placed_date_key) REFERENCES analytics.dim_date (date_key); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_order ADD CONSTRAINT fk_fo_completed_date FOREIGN KEY (completed_date_key) REFERENCES analytics.dim_date (date_key); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_order ADD CONSTRAINT fk_fo_restaurant FOREIGN KEY (restaurant_sk) REFERENCES analytics.dim_restaurant (restaurant_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_order ADD CONSTRAINT fk_fo_branch FOREIGN KEY (branch_sk) REFERENCES analytics.dim_branch (branch_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_order ADD CONSTRAINT fk_fo_customer FOREIGN KEY (customer_sk) REFERENCES analytics.dim_customer (customer_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_order ADD CONSTRAINT fk_fo_zone FOREIGN KEY (zone_sk) REFERENCES analytics.dim_delivery_zone (zone_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_order ADD CONSTRAINT fk_fo_coupon FOREIGN KEY (coupon_sk) REFERENCES analytics.dim_coupon (coupon_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- ---------- FACT_ORDER_ITEM FOREIGN KEYS ----------
DO $$ BEGIN ALTER TABLE analytics.fact_order_item ADD CONSTRAINT fk_foi_placed_date FOREIGN KEY (placed_date_key) REFERENCES analytics.dim_date (date_key); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_order_item ADD CONSTRAINT fk_foi_restaurant FOREIGN KEY (restaurant_sk) REFERENCES analytics.dim_restaurant (restaurant_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_order_item ADD CONSTRAINT fk_foi_branch FOREIGN KEY (branch_sk) REFERENCES analytics.dim_branch (branch_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_order_item ADD CONSTRAINT fk_foi_customer FOREIGN KEY (customer_sk) REFERENCES analytics.dim_customer (customer_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_order_item ADD CONSTRAINT fk_foi_product FOREIGN KEY (product_sk) REFERENCES analytics.dim_product (product_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_order_item ADD CONSTRAINT fk_foi_category FOREIGN KEY (category_sk) REFERENCES analytics.dim_category (category_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- ---------- FACT_PAYMENT FOREIGN KEYS ----------
DO $$ BEGIN ALTER TABLE analytics.fact_payment ADD CONSTRAINT fk_fp_created_date FOREIGN KEY (created_date_key) REFERENCES analytics.dim_date (date_key); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_payment ADD CONSTRAINT fk_fp_paid_date FOREIGN KEY (paid_date_key) REFERENCES analytics.dim_date (date_key); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_payment ADD CONSTRAINT fk_fp_restaurant FOREIGN KEY (restaurant_sk) REFERENCES analytics.dim_restaurant (restaurant_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_payment ADD CONSTRAINT fk_fp_branch FOREIGN KEY (branch_sk) REFERENCES analytics.dim_branch (branch_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_payment ADD CONSTRAINT fk_fp_customer FOREIGN KEY (customer_sk) REFERENCES analytics.dim_customer (customer_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_payment ADD CONSTRAINT fk_fp_payment_method FOREIGN KEY (payment_method_sk) REFERENCES analytics.dim_payment_method (payment_method_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- ---------- FACT_REVIEW FOREIGN KEYS ----------
DO $$ BEGIN ALTER TABLE analytics.fact_review ADD CONSTRAINT fk_fr_review_date FOREIGN KEY (review_date_key) REFERENCES analytics.dim_date (date_key); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_review ADD CONSTRAINT fk_fr_restaurant FOREIGN KEY (restaurant_sk) REFERENCES analytics.dim_restaurant (restaurant_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_review ADD CONSTRAINT fk_fr_branch FOREIGN KEY (branch_sk) REFERENCES analytics.dim_branch (branch_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_review ADD CONSTRAINT fk_fr_customer FOREIGN KEY (customer_sk) REFERENCES analytics.dim_customer (customer_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_review ADD CONSTRAINT fk_fr_product FOREIGN KEY (product_sk) REFERENCES analytics.dim_product (product_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN ALTER TABLE analytics.fact_review ADD CONSTRAINT fk_fr_category FOREIGN KEY (category_sk) REFERENCES analytics.dim_category (category_sk); EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- ---------- ANALYTICAL INDEXES (NON-REDUNDANT) ----------
CREATE INDEX IF NOT EXISTS idx_fo_placed_status     ON analytics.fact_order (placed_date_key, is_completed);
CREATE INDEX IF NOT EXISTS idx_fo_branch_date       ON analytics.fact_order (branch_sk, placed_date_key);
CREATE INDEX IF NOT EXISTS idx_fo_coupon_type       ON analytics.fact_order (coupon_sk, order_type) WHERE coupon_sk > 0;
CREATE INDEX IF NOT EXISTS idx_fo_customer          ON analytics.fact_order (customer_sk);

CREATE INDEX IF NOT EXISTS idx_foi_product_comp     ON analytics.fact_order_item (product_sk, is_completed_order);
CREATE INDEX IF NOT EXISTS idx_foi_category_date    ON analytics.fact_order_item (category_sk, placed_date_key);
CREATE INDEX IF NOT EXISTS idx_foi_order_id         ON analytics.fact_order_item (order_id);

CREATE INDEX IF NOT EXISTS idx_fp_method_status     ON analytics.fact_payment (payment_method_sk, payment_status);
CREATE INDEX IF NOT EXISTS idx_fp_order_id          ON analytics.fact_payment (order_id);

CREATE INDEX IF NOT EXISTS idx_fr_product_comp      ON analytics.fact_review (product_sk, is_completed_order_review);
CREATE INDEX IF NOT EXISTS idx_fr_branch_comp       ON analytics.fact_review (branch_sk, is_completed_order_review);

-- ---------- STATISTICS REFRESH ----------
ANALYZE analytics.dim_date;
ANALYZE analytics.dim_restaurant;
ANALYZE analytics.dim_branch;
ANALYZE analytics.dim_customer;
ANALYZE analytics.dim_category;
ANALYZE analytics.dim_product;
ANALYZE analytics.dim_payment_method;
ANALYZE analytics.dim_coupon;
ANALYZE analytics.dim_delivery_zone;
ANALYZE analytics.fact_order;
ANALYZE analytics.fact_order_item;
ANALYZE analytics.fact_payment;
ANALYZE analytics.fact_review;
