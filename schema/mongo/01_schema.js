const ecommerce = db.getSiblingDB("ecommerce");

// Create a Collection for products to store their various attributes.
ecommerce.createCollection("product_attributes", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["product_id", "attributes"],
      properties: {
        product_id: {
          bsonType: ["int", "long"],
        },
        attributes: {
          bsonType: "object",
        },
      },
    },
  },
});

ecommerce.product_attributes.createIndex({ product_id: 1 }, { unique: true });

// Create a Collection that records user behavior, to be used for behavioral analysis.
ecommerce.createCollection("user_events", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: [
        "user_id",
        "session_id",
        "event_type",
        "device_type",
        "timestamp",
      ],
      properties: {
        user_id: {
          bsonType: ["int", "long"],
        },
        session_id: {
          bsonType: "string",
        },
        event_type: {
          enum: [
            "view",
            "search",
            "click",
            "cart_add",
            "cart_remove",
            "cart_update",
          ],
        },
        device_type: {
          enum: ["laptop", "tablet", "phone"],
        },
        timestamp: {
          bsonType: "date",
        },
        product_id: {
          bsonType: ["int", "long"],
        },
        variant_id: {
          bsonType: ["int", "long"],
        },
        cart_id: {
          bsonType: ["int", "long"],
        },
        search_term: {
          bsonType: "string",
        },
        duration_seconds: {
          bsonType: "int",
        },
        quantity: {
          bsonType: "int",
        },
      },
    },
  },
});

// Create indexes for user behavior queries.
ecommerce.user_events.createIndex({
  user_id: 1,
  event_type: 1,
  timestamp: -1,
});

ecommerce.user_events.createIndex({
  event_type: 1,
  product_id: 1,
});
