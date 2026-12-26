# 🍃 Twiggy Genie – AI Food Ordering Agent

An AI-powered conversational food ordering application that allows users to discover restaurants, explore menus, manage carts, preview orders, place orders, and track or cancel orders using natural language.

## 1. Project Overview

Twiggy Genie is an AI-based food ordering agent designed to simplify the food ordering experience. Users can interact with the agent using natural language instead of manually navigating multiple pages.

For example:

> "Find vegetarian food in Bengaluru under ₹500, without peanuts."

The agent uses MCP tools to retrieve restaurant and menu information, manage carts, and assist with the order lifecycle.

## 2. Key Features

- **Restaurant Search:** Discover restaurants based on city and preferences.
- **Menu Browsing:** View restaurant menus and available dishes.
- **Smart Cart Management:** Add, view, remove, and clear cart items.
- **Order Preview:** Review cart items and total price before checkout.
- **Order Placement:** Place orders after explicit user confirmation.
- **Order Tracking:** Retrieve order details and status.
- **Order Cancellation:** Cancel eligible placed orders.
- **AI Conversational Interface:** Interact using natural language.
- **Personalized Recommendations:** Consider dietary preferences, allergens, location, and budget.
- **Safety Validation:** Enforce restrictions through backend validation.

## 3. Technology Stack

| Component | Technology |
|---|---|
| Frontend | React.js, Vite |
| Backend | Python, FastAPI |
| Database | Supabase PostgreSQL |
| AI Model | Groq API |
| MCP Integration | Model Context Protocol |
| API Communication | REST API |
| Styling | CSS |
| Development Tools | VS Code, Python, Node.js |

## 4. System Architecture

The project consists of three main components:

### A. Genie Web Application
- Provides a conversational chat interface.
- Displays restaurant and menu information.
- Shows tool execution status.
- Provides a live cart and order management interface.

### B. Twiggy Commerce API
- Handles restaurant and menu information.
- Manages user profiles and authentication.
- Handles cart operations.
- Validates and processes orders.
- Supports order tracking and cancellation.

### C. Twiggy MCP Server
- Exposes commerce functionality through MCP tools.
- Authenticates requests using bearer tokens.
- Connects the AI agent with backend operations.

## 5. MCP Tools

The MCP server exposes eight tools:

| Tool | Description |
|---|---|
| `search_restaurants` | Search restaurants |
| `get_menu` | Retrieve restaurant menus |
| `add_to_cart` | Add dishes to cart |
| `view_cart` | View cart contents |
| `preview_order` | Preview order details |
| `place_order` | Place a confirmed order |
| `track_order` | Track an order |
| `cancel_order` | Cancel an eligible order |

## 6. Dataset

The project uses a food ordering dataset containing:

- 120 Restaurants
- 3,000 Dishes
- 40 Sample User Intents

Dataset files:

- `restaurants.json`
- `dishes.json`
- `intents.json`

## 7. Safety and Validation

Twiggy Genie implements backend-enforced safety mechanisms:

- Dietary preference validation.
- Allergen restriction checks.
- User budget validation.
- Restaurant availability checks.
- Additional confirmation for orders exceeding ₹2,000.
- User-specific authentication and authorization.
- Confirmation token validation before order placement.
- Protection against prompt injection in restaurant descriptions.

The backend remains the final authority for order validation.

## 8. Project Structure

```text
twiggy-genie/
│
├── backend/
│   ├── main.py
│   ├── auth.py
│   ├── database.py
│   ├── cart.py
│   ├── orders.py
│   ├── tracking.py
│   └── ai_agent.py
│
├── frontend/
│   ├── src/
│   │   └── App.jsx
│   └── vite.config.js
│
├── mcp-server/
│   └── server.py
│
├── data/
│   ├── restaurants.json
│   ├── dishes.json
│   ├── intents.json
│   └── README.md
│
├── evaluations/
│   ├── test_cases.json
│   ├── run_evaluation.py
│   └── results.json
│
├── tests/
├── .env
├── .gitignore
├── README.md
└── ARCHITECTURE.md
```

## 9. Installation and Setup

### Prerequisites

- Python 3.11 or later
- Node.js and npm
- Supabase account
- Groq API key

### Step 1: Clone the Repository

```bash
git clone <your-github-repository-url>
cd twiggy-genie
```

### Step 2: Create Python Virtual Environment

```bash
python -m venv .venv
```

Activate it on Windows:

```bash
.venv\Scripts\activate
```

Install required dependencies:

```bash
pip install fastapi uvicorn sqlalchemy "psycopg[binary]" pydantic python-dotenv python-jose[cryptography] "passlib[bcrypt]" "mcp<2" groq requests
```

### Step 3: Configure Environment Variables

Create a `.env` file in the project root.

```env
DATABASE_URL=your_supabase_database_url
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
MCP_SERVER_URL=http://127.0.0.1:8001/mcp
```

Never upload your `.env` file or expose API keys publicly.

### Step 4: Start Backend

```bash
python -m uvicorn main:app --reload --app-dir backend
```

Backend URL:

`http://127.0.0.1:8000`

API documentation:

`http://127.0.0.1:8000/docs`

### Step 5: Start MCP Server

Open another terminal:

```bash
python mcp-server/server.py
```

MCP server URL:

`http://127.0.0.1:8001/mcp`

### Step 6: Start Frontend

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

Frontend URL:

`http://localhost:5173`

## 10. Evaluation

The project includes 25 evaluation test cases covering:

- Restaurant search
- Menu retrieval
- Cart operations
- Order preview and confirmation
- Order tracking and cancellation
- Allergen and dietary safety
- Closed restaurant validation
- Budget and high-value order safety
- Prompt injection protection
- Multi-turn conversations
- Invalid requests

Run the evaluation:

```bash
python evaluations/run_evaluation.py
```

**Evaluation status:** The latest evaluation attempt was inconclusive because of Groq rate limits and backend HTTP errors. The results should not be interpreted as final functional accuracy. A fresh evaluation is required after resolving these issues.

## 11. Future Enhancements

- Improve AI response reliability and rate-limit handling.
- Add real-time delivery tracking.
- Improve personalized food recommendations.
- Add payment gateway integration.
- Enhance frontend responsiveness.
- Expand evaluation coverage and automated safety checks.

## 12. Conclusion

Twiggy Genie demonstrates how AI agents and the Model Context Protocol can be integrated with a food ordering platform. It combines conversational AI, backend APIs, database operations, and safety validation to provide a natural and structured food ordering experience.

**Project:** Twiggy Genie – AI Food Ordering Agent