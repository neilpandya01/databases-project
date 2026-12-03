# Redis Design

Redis stores user sessions, active carts, recently viewed products, and available stock. It provides fast access to frequently used data.

## 1. Key Structures

| Key                      | Type       | Fields / Value        |
| ------------------------ | ---------- | --------------------- |
| `session:{session_id}`   | Hash       | user_id, device_type  |
| `active_cart:{user_id}`  | String     | cart_id               |
| `cart:{cart_id}:items`   | Hash       | variant_id, quantity  |
| `recent_views:{user_id}` | Sorted Set | product_id, timestamp |
| `stock:{variant_id}`     | String     | quantity_available    |

### Example Usage

All IDs below are examples from `schema/redis/example.redis`. Run the example commands first to create the test data.

To find a user's active cart and its items:

```redis
HGET session:project_test_tablet user_id
GET active_cart:1
HGETALL cart:3001:items
```

The session returns the user ID (1), which is used to find the cart ID (3001). The cart ID is then used to get the variant IDs and quantities.

To get the five most recently viewed products:

```redis
ZREVRANGE recent_views:1 0 4 WITHSCORES
```

The members are product IDs, and the scores are Unix timestamps in seconds.

To check the available stock of product variants:

```redis
GET stock:5001
MGET stock:5001 stock:5002 stock:5003
```

## 2. Sessions

Each session stores the user ID and device type. A user can have different sessions on different devices.

Each session has a TTL of 30 minutes. The TTL is refreshed on each valid request using EXPIRE. If the user is inactive for 30 minutes, the session expires and the user needs to log in again.

Sessions with the same user ID can access the same active cart. Since carts are linked to user IDs rather than session IDs, session expiration does not affect cart data.

## 3. Active Carts

The `active_cart` key stores the current cart ID of a user. Cart items are stored in a Hash, with variant IDs as fields and quantities as values.

Users can access the same cart from different devices. Product names and prices are not cached because they are already stored in MySQL.

MySQL stores the original cart data. Redis allows users to quickly access their active carts and item quantities.

## 4. Recently Viewed Products

We use a Sorted Set to store recently viewed products. The product ID is the member, and the Unix timestamp of the last view is the score.

When a user views the same product again, its score is updated. Redis can return the most recently viewed products in time order.

MongoDB stores the full viewing history.

## 5. Stock Counters

Redis stores the available stock of each product variant.

We use variant IDs instead of product IDs because different sizes and colors can have different stock levels.

The available stock is taken from `quantity_available` in MySQL.

## 6. Data Consistency

User, product, variant, and cart IDs must match the IDs in MySQL. Session IDs must also match those used in MongoDB events.

Cart and stock changes are first saved in MySQL and then updated in Redis. Closed carts are removed from the cache.

If cached data is missing or outdated, it can be rebuilt from MySQL or MongoDB. MySQL is used to check the final price and stock during checkout.

When a user views a product, Redis is updated first. The viewing event is then sent to MongoDB asynchronously, so the user does not need to wait for the MongoDB write.

If the app fails before an event is saved in MongoDB, that event may be missing when the Redis cache is rebuilt.

## 7. Setup

Redis version: 7.2

Database: `0`

Port: `6379`

With the Redis service running from Docker Compose, run the following command from the project root:

```bash
docker compose exec redis redis-cli
```

Use `PING` to check the connection.

Redis does not require schema initialization. Keys are created when data is inserted.

The file `schema/redis/example.redis` contains example commands for testing only. The actual data will be loaded by the data loader.

## 8. Testing

The Redis commands were tested locally using Redis 8.

- Created and retrieved sessions.
- Set, checked, and refreshed the 30-minute TTL for sessions.
- Created carts and updated item quantities.
- Added, sorted, and updated recently viewed products.
- Retrieved and updated stock values.
