-- 기존 enshora_user에 User API를 배포하기 전에 적용합니다.
ALTER TABLE orders
    ADD COLUMN IF NOT EXISTS is_stock_deducted BOOLEAN NOT NULL DEFAULT 0 AFTER payment_request_id;
