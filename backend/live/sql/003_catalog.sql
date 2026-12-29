-- 카테고리 토픽이 없는 동안 최초 이관과 목록 변경 시 갱신한다.
INSERT INTO category_catalog (id, code)
SELECT   c.id
       , c.code
FROM     enshora_user.categories c
WHERE    TRUE
ON DUPLICATE KEY UPDATE code = VALUES(code);
