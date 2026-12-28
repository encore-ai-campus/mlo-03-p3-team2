-- 개발용. 저장소 루트에서 MariaDB CLI로 접속한 뒤 아래 명령을 실행한다.
-- SOURCE scripts/db/temp_admin_metrics.sql
-- 전용 DB 생성 권한이 필요하다. 실제 관리자 DB와 Kafka에는 쓰지 않는다.
CREATE DATABASE IF NOT EXISTS enshora_admin_dummy CHARACTER SET utf8mb4;
USE enshora_admin_dummy;
SOURCE backend/admin/sql/002_admin_realtime.sql

DELIMITER //
BEGIN NOT ATOMIC
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    IF DATABASE() <> 'enshora_admin_dummy' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '더미 DB를 선택하세요.';
    END IF;
    START TRANSACTION;
    IF EXISTS (SELECT 1 FROM admin_realtime_metrics)
       OR EXISTS (SELECT 1 FROM admin_realtime_bootstrap)
       OR EXISTS (SELECT 1 FROM admin_realtime_offsets)
       OR EXISTS (SELECT 1 FROM admin_realtime_products)
       OR EXISTS (SELECT 1 FROM admin_realtime_broadcasts)
       OR EXISTS (SELECT 1 FROM admin_realtime_chat_messages)
       OR EXISTS (SELECT 1 FROM admin_realtime_likes)
       OR EXISTS (SELECT 1 FROM admin_realtime_orders)
       OR EXISTS (SELECT 1 FROM admin_realtime_order_items) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '기존 데이터가 있어 적재를 중단합니다.';
    END IF;

    INSERT INTO admin_realtime_products (product_id) VALUES (1), (2), (3);
    INSERT INTO admin_realtime_broadcasts (broadcast_id, broadcast_type)
    VALUES (10, 'live'), (11, 'live');
    INSERT INTO admin_realtime_chat_messages (message_id, broadcast_id)
    VALUES (1, 10), (2, 10), (3, 11);
    INSERT INTO admin_realtime_likes (broadcast_id, user_id, tap_count)
    VALUES (10, 1, 5), (11, 2, 3);
    INSERT INTO admin_realtime_orders (order_id, status, total_amount)
    VALUES (1, 'paid', 18000), (2, 'paid', 12000), (3, 'pending', 5000);
    INSERT INTO admin_realtime_order_items
        (item_id, order_id, source_broadcast_id, list_price_snapshot, discount_rate_snapshot, quantity)
    VALUES (1, 1, 10, 10000, 10, 2), (2, 2, 11, 12000, 0, 1), (3, 3, 11, 5000, 0, 1);

    INSERT INTO admin_realtime_metrics
        (id, product_count, broadcast_count, chat_count, like_count,
         order_count, paid_order_count, paid_order_amount)
    SELECT   1
           , (SELECT COUNT(*) FROM admin_realtime_products)
           , (SELECT COUNT(*) FROM admin_realtime_broadcasts WHERE broadcast_type = 'live')
           , (SELECT COUNT(*) FROM admin_realtime_chat_messages)
           , (SELECT SUM(tap_count) FROM admin_realtime_likes)
           , COUNT(*)
           , SUM(status = 'paid')
           , SUM(CASE WHEN status = 'paid' THEN total_amount ELSE 0 END)
    FROM     admin_realtime_orders;
    COMMIT;
END//
DELIMITER ;

SELECT * FROM enshora_admin_dummy.admin_realtime_metrics;
