"""기존 수동 users 스키마를 Alembic 기준 리비전으로 등록합니다."""

import sqlalchemy as sa
from alembic import context, op

revision = "20261219_users_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 수동 생성 DB에서는 스키마 대조 후 이 리비전을 stamp로 등록합니다.
    op.execute(
        """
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
  COMMENT = '사용자 및 관리자 계정'
        """
    )


def downgrade() -> None:
    if context.is_offline_mode():
        raise RuntimeError(
            "users 삭제 전 데이터 확인이 필요하므로 온라인에서만 가능합니다."
        )
    if op.get_bind().scalar(sa.text("SELECT 1 FROM users LIMIT 1")) is not None:
        raise RuntimeError("회원이 있는 users 테이블은 삭제할 수 없습니다.")
    op.drop_table("users")
