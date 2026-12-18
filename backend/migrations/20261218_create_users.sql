-- 대상: enshora DB, MySQL 8.0.16 이상 또는 MariaDB 10.2.1 이상
-- 계정 데이터나 비밀번호 원문을 포함하지 않는 테이블 생성 SQL입니다.
-- 기존 users 테이블이 있으면 오류로 중단하여 잘못된 중복 적용을 알립니다.
-- 시간은 UTC 기준입니다. 이후 애플리케이션의 DB 연결도 UTC로 설정해야 합니다.

USE enshora;
SET NAMES utf8mb4;
SET SESSION time_zone = '+00:00';

CREATE TABLE users (
    id BIGINT NOT NULL AUTO_INCREMENT COMMENT '내부 회원 번호',
    login_id VARCHAR(50) NOT NULL COMMENT '로그인 아이디',
    password_hash VARCHAR(255) NOT NULL COMMENT '비밀번호 해시',
    email VARCHAR(254) NOT NULL COMMENT '이메일',
    role VARCHAR(10) COLLATE utf8mb4_bin NOT NULL DEFAULT 'user' COMMENT 'user 또는 admin',
    is_active BOOLEAN NOT NULL DEFAULT TRUE COMMENT '계정 활성 여부',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '가입 시각',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP COMMENT '마지막 수정 시각',
    CONSTRAINT pk_users PRIMARY KEY (id),
    CONSTRAINT uq_users_login_id UNIQUE (login_id),
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT ck_users_role CHECK (role IN ('user', 'admin')),
    CONSTRAINT ck_users_is_active CHECK (is_active IN (0, 1))
) ENGINE = InnoDB
  DEFAULT CHARACTER SET = utf8mb4
  COLLATE = utf8mb4_unicode_ci
  COMMENT = '사용자 및 관리자 계정';

-- 아이디·이메일은 대소문자를 구분하지 않고 중복을 검사합니다.
-- 관리자 계정은 별도로 생성합니다. 공개 회원가입에서는 role을 user로 지정해야 합니다.
