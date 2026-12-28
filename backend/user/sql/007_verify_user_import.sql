-- 승인된 이관 이후 동일한 DB 서버에서 원본·대상의 다음 PK를 비교합니다.
SELECT   src.TABLE_NAME
       , src.AUTO_INCREMENT AS source_next_id
       , dst.AUTO_INCREMENT AS user_next_id
       , CASE WHEN dst.AUTO_INCREMENT < src.AUTO_INCREMENT
              THEN CONCAT('ALTER TABLE enshora_user.', dst.TABLE_NAME, ' AUTO_INCREMENT = ', src.AUTO_INCREMENT, ';')
         END AS keep_source_sequence
FROM     information_schema.TABLES src
JOIN     information_schema.TABLES dst
ON       dst.TABLE_SCHEMA = 'enshora_user'
AND      dst.TABLE_NAME = src.TABLE_NAME
WHERE    src.TABLE_SCHEMA = 'enshora'
ORDER BY src.TABLE_NAME;
