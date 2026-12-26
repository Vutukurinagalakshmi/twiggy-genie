# Twiggy Genie – System Architecture

## 1. Overview

Twiggy Genie follows a modular architecture consisting of a React frontend, FastAPI commerce backend, AI agent, MCP server, and Supabase PostgreSQL database.

The architecture enables users to interact with food ordering services through natural language while maintaining backend-enforced validation and security.

## 2. Architecture Diagram

```text
                 USER
                   |
                   v
        +----------------------+
        |   Genie Web App      |
        |   React + Vite       |
        |                      |
        | Chat | Menu | Cart   |
        +----------------------+
                   |
          +--------+---------+
          |                  |
          v                  v
 +----------------+   +------------------+
 | AI Agent       |   | Commerce API     |
 | Groq API       |   | FastAPI          |
 |                |   |                  |
 +----------------+   +------------------+
          |                  |
          v                  |
 +----------------+          |
 | MCP Server     |----------+
 | Streamable HTTP|
 |                |
 +----------------+
          |
          v
 +----------------------+
 | Supabase PostgreSQL  |
 |                      |
 | Users                |
 | Restaurants          |
 | Dishes               |
 | Carts                |
 | Orders               |
 | Confirmations        |
 +----------------------+
```

## 3. Main Components

### 3.1 Frontend – React and Vite

The frontend provides the user interface.

Responsibilities:
- Conversational chat interface.
- Display restaurant and menu information.
- Manage cart items.
- Show order previews.
- Place orders after user confirmation.
- Track and cancel orders.
- Display AI tool execution status.

### 3.2 AI Agent – Groq API

The AI agent interprets natural-language requests and determines which MCP tools are required.

Responsibilities:
- Understand user preferences.
- Interpret restaurant and food requests.
- Select appropriate MCP tools.
- Maintain multi-turn conversation context.
- Present tool results in conversational responses.
- Respect dietary and safety instructions.

### 3.3 MCP Server – Model Context Protocol

The MCP server exposes commerce functionality as tools through Streamable HTTP.

Available tools:

1. search_restaurants
2. get_menu
3. add_to_cart
4. view_cart
5. preview_order
6. place_order
7. track_order
8. cancel_order

It uses bearer-token authentication to identify the user.

### 3.4 Commerce API – FastAPI

The commerce backend manages application business logic.

Responsibilities:
- User authentication.
- Restaurant and menu APIs.
- Cart management.
- Order preview and confirmation.
- Order placement.
- Order tracking and cancellation.
- Dietary, allergen, and budget validation.

### 3.5 Database – Supabase PostgreSQL

Supabase stores application data.

Main tables:
- users
- restaurants
- dishes
- carts
- cart_items
- orders
- order_items
- order_confirmations

## 4. Request Flow

### Restaurant Search

1. User enters a restaurant search request.
2. Frontend sends the message to the AI agent.
3. AI agent selects the search_restaurants MCP tool.
4. MCP server invokes the commerce functionality.
5. Backend retrieves matching restaurants.
6. Results are returned to the AI agent.
7. Frontend displays the response.

### Menu Retrieval

1. User selects a restaurant.
2. AI agent calls get_menu.
3. Backend retrieves available dishes.
4. Dietary preferences and allergen restrictions are applied.
5. The filtered menu is returned to the user.

### Cart Management

1. User requests to add a dish.
2. AI agent calls add_to_cart.
3. Backend validates the dish and user profile.
4. Cart information is updated in PostgreSQL.
5. Updated cart details are returned.

### Order Placement

1. User requests an order preview.
2. Backend validates cart contents, budget, restaurant availability, and profile restrictions.
3. Backend generates a short-lived confirmation token.
4. User explicitly confirms the order.
5. Backend verifies the token and cart state.
6. The order and order items are saved in PostgreSQL.
7. The user receives an order ID.

### Order Tracking and Cancellation

1. User requests order status.
2. AI agent calls track_order.
3. Backend retrieves the authenticated user's order.
4. For cancellation, cancel_order validates eligibility.
5. The updated order status is returned.

## 5. Security and Safety

The system implements:

- Bearer-token authentication.
- User-specific cart and order access.
- Dietary preference validation.
- Allergen restriction enforcement.
- Budget validation.
- Restaurant availability checks.
- Additional confirmation for high-value orders.
- Time-limited order confirmation tokens.
- Protection against prompt injection through backend-controlled validation.

## 6. Technology Summary

| Layer | Technology |
|---|---|
| User Interface | React.js, Vite |
| AI Agent | Groq API |
| MCP Communication | Model Context Protocol |
| MCP Transport | Streamable HTTP |
| Backend | FastAPI |
| Database | Supabase PostgreSQL |
| Programming Language | Python, JavaScript |

## 7. Conclusion

Twiggy Genie uses a modular architecture to integrate conversational AI with food ordering operations. The MCP server provides a structured interface between the AI agent and commerce functionality, while the FastAPI backend enforces business rules and security.

This architecture supports extensibility, maintainability, and safer AI-assisted food ordering.