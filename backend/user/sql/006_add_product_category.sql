-- 기존 enshora_user에 User API를 배포하기 전에 적용합니다.
ALTER TABLE products
    ADD COLUMN IF NOT EXISTS category_id BIGINT UNSIGNED DEFAULT NULL AFTER id
  , ADD INDEX IF NOT EXISTS ix_products_category_id (category_id, id)
  , ADD CONSTRAINT fk_products_category FOREIGN KEY IF NOT EXISTS (category_id) REFERENCES categories (id);
