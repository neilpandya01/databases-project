SELECT COUNT(*) carts_created,
    SUM(status <> 'converted') carts_not_converted,
    ROUND(100 * SUM(status <> 'converted') / NULLIF(COUNT(*), 0), 2) pct_not_converted
FROM carts
WHERE created_at >= NOW() - INTERVAL 30 DAY;