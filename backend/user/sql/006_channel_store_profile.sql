-- enshora_user를 선택한 연결에서 실행합니다.
-- 채널 상점 소개와 배너 정보를 추가합니다. 기존 채널은 NULL로 유지합니다.

ALTER TABLE channels
    ADD COLUMN description VARCHAR(500) DEFAULT NULL AFTER name,
    ADD COLUMN banner_url  VARCHAR(2048) DEFAULT NULL AFTER avatar_url;
