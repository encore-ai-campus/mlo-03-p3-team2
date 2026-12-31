-- 기존 enshora_live에 녹화 선택 기능을 배포하기 전에 적용한다.
ALTER TABLE broadcasts
ADD COLUMN  is_recording_enabled BOOLEAN NOT NULL DEFAULT TRUE AFTER ended_at;
