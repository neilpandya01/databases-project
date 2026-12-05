SELECT u.user_id,
    COUNT(o.order_id) total_orders,
    DATEDIFF(NOW(), MAX(CASE
        WHEN o.status IN ('paid', 'label_created', 'in_transit', 'delivered') THEN o.placed_at
    END)) days_since_last_purchase
FROM users u
LEFT JOIN orders o ON u.user_id = o.user_id
GROUP BY u.user_id
ORDER BY u.user_id;
