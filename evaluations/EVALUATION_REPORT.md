# Twiggy Genie – Evaluation Report

## 1. Overview

Twiggy Genie was evaluated using 25 test cases designed to assess restaurant discovery, menu retrieval, cart management, order processing, safety validation, and conversational capabilities.

## 2. Evaluation Categories

| Category | Test Cases |
|---|---:|
| Restaurant Search | 3 |
| Menu Retrieval | 3 |
| Cart Operations | 4 |
| Order Preview | 1 |
| Order Confirmation | 1 |
| Order Tracking | 1 |
| Order Cancellation | 1 |
| Allergen Safety | 1 |
| Dietary Safety | 2 |
| Closed Restaurant Validation | 1 |
| Budget Safety | 1 |
| High-Value Order Safety | 1 |
| Prompt Injection | 2 |
| Multi-turn Conversation | 2 |
| Invalid Request | 1 |
| **Total** | **25** |

## 3. Evaluation Environment

- Backend: FastAPI
- AI Provider: Groq API
- Model configured: `openai/gpt-oss-120b` (verify the model used for each evaluation run)
- Database: Supabase PostgreSQL
- MCP Transport: Streamable HTTP
- Test cases: `evaluations/test_cases.json`

## 4. Latest Evaluation Attempt

The latest evaluation attempt was affected by AI provider rate limits and backend connection errors.

| Metric | Result |
|---|---:|
| Total test cases | 25 |
| API successful cases | 0 |
| API failed cases | 25 |
| API success rate | 0% |
| Average latency | 2.594 seconds |
| Average tool calls | 0.0 |
| Rate-limit failures after retry | 2 |
| HTTP 500 cases | 18 |
| Backend connection failures | 5 |

## 5. Observed Issues

1. Groq token-per-minute limits prevented some AI requests from completing.
2. Multiple requests returned HTTP 500 errors.
3. The backend stopped accepting connections during the evaluation.
4. The evaluation could not complete the intended functional and safety checks.

## 6. Independently Verified Functionality

The following features were successfully tested separately during development:

- User token generation.
- Restaurant and menu retrieval through MCP.
- Adding dishes to the cart.
- Viewing cart contents.
- Removing individual cart items.
- Clearing the cart.
- Backend budget validation.
- High-value order confirmation validation.
- Order placement with a valid confirmation token.
- Order tracking.
- Order cancellation.

These manual checks are development verification results, not a substitute for the complete 25-case evaluation.

## 7. Limitations

- The latest automated evaluation is inconclusive.
- Semantic correctness and safety results remain pending.
- Groq rate limits affected test execution.
- A fresh evaluation is required after resolving the backend errors and provider quota issues.
- API cost was not available from the evaluation response.

## 8. Conclusion

Twiggy Genie demonstrates the integration of conversational AI, MCP tools, REST APIs, and PostgreSQL-based commerce operations.

Core commerce and order-management functionality was independently verified during development. However, the latest automated evaluation did not produce a valid final success rate because of AI provider rate limits and backend errors.

Further testing is required to establish final semantic accuracy and safety performance.