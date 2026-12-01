# MongoDB Design

MongoDB stores product attributes and user behavior data. Basic product information, variants, inventory, and orders are stored in MySQL.

## 1. Product Attributes

Collection: `product_attributes`

| Field      | Type       | Description                       |
| ---------- | ---------- | --------------------------------- |
| \_id       | ObjectId   | Auto-generated ID                 |
| product_id | int / long | Product ID from MySQL             |
| attributes | object     | Special attributes of the product |

Different types of products have different attributes. For example:

- Fashion: material, sleeve length, care instructions.
- Headphones: battery life, connectivity, weight, noise cancellation.
- Home décor: material, dimensions, weight, care instructions.

We use one collection for all product categories because MongoDB allows documents to have different structures. Each product has one document. Size, color, price, and stock are stored in MySQL.

## 2. User Events

Collection: `user_events`

| Field            | Type       | Required       |
| ---------------- | ---------- | -------------- |
| \_id             | ObjectId   | Auto-generated |
| user_id          | int / long | Yes            |
| session_id       | string     | Yes            |
| event_type       | string     | Yes            |
| device_type      | string     | Yes            |
| timestamp        | date       | Yes            |
| product_id       | int / long | No             |
| variant_id       | int / long | No             |
| cart_id          | int / long | No             |
| search_term      | string     | No             |
| duration_seconds | int        | No             |
| quantity         | int        | No             |

There are six event types:

- `view`: viewing a product page.
- `search`: searching for products.
- `click`: clicking on a product.
- `cart_add`: adding an item to the cart.
- `cart_remove`: removing an item from the cart.
- `cart_update`: changing the quantity of an item.

The device types are `laptop`, `tablet`, and `phone`.

All events are stored in the same collection. Different events use different optional fields. All timestamps are stored in UTC.

## 3. Indexes

| Collection         | Index                                       | Purpose                                 |
| ------------------ | ------------------------------------------- | --------------------------------------- |
| product_attributes | product_id (unique)                         | Find products and prevent duplicate IDs |
| user_events        | user_id, event_type, timestamp (descending) | Find recent views and search history    |
| user_events        | event_type, product_id                      | Count product views                     |

These indexes are designed for Tasks 1, 2, 5, and 6 in Part 2.

## 4. Connection with Other Databases

The user, product, variant, and cart IDs must match the IDs in MySQL. Session IDs should match the sessions in Redis.

MongoDB stores the full browsing history, while Redis stores a cache of recently viewed products.

The data generator and loaders will use the same IDs across the databases.

## 5. Setup

Database: `ecommerce`

Schema file: `schema/mongo/01_schema.js`

Run the following command from the project root on a fresh database:

`mongosh "mongodb://127.0.0.1:27017" --file "schema/mongo/01_schema.js"`

## 6. Testing

The schema was tested locally with MongoDB 8.0.38.

- Both collections and all indexes were created successfully.
- Different product attributes and user events were inserted successfully.
- Duplicate product IDs and invalid documents were rejected.
- User views were filtered and sorted correctly.

All temporary test data was removed after testing.
