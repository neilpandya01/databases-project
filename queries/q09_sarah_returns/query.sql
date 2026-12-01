SET @sarah_id = (SELECT user_id FROM users WHERE first_name = 'Sarah' ORDER BY user_id LIMIT 1);

SELECT p.name product_name, pv.size, pv.color, ri.resolution, r.status return_status, 
    rf.status refund_status, ri.refund_amount, ri.restocking_fee
FROM orders o
INNER JOIN returns r ON o.order_id = r.order_id
INNER JOIN return_items ri ON r.return_id = ri.return_id
INNER JOIN order_items oi ON ri.order_item_id = oi.order_item_id
INNER JOIN product_variants pv ON oi.variant_id = pv.variant_id
INNER JOIN products p ON pv.product_id = p.product_id
LEFT JOIN refunds rf ON r.return_id = rf.return_id
WHERE o.user_id = @sarah_id
ORDER BY r.requested_at, r.return_id, ri.return_item_id;