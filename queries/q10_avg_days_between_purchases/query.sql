SET @sarah_id = (SELECT user_id FROM users WHERE first_name = 'Sarah' ORDER BY user_id LIMIT 1);

WITH gaps AS (
	SELECT placed_at, LAG(placed_at) OVER (ORDER BY placed_at) prev_placed_at
	FROM orders
	WHERE user_id = @sarah_id
	AND status IN ('paid', 'label_created', 'in_transit', 'delivered')
	ORDER BY placed_at
)
SELECT COUNT(prev_placed_at) gap_count, AVG(DATEDIFF(placed_at, prev_placed_at)) avg_days_between_purchases
FROM gaps
WHERE prev_placed_at IS NOT NULL;