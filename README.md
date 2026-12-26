\# Twiggy Genie



An AI-assisted food ordering platform that helps users discover restaurants, explore menus, manage carts, preview orders, and track deliveries through a conversational interface.



\## Project Overview



Twiggy Genie combines a food commerce backend, a React frontend, and a remote Model Context Protocol (MCP) server.



Users can:

\- Search restaurants by city and cuisine.

\- Browse restaurant menus.

\- Get food recommendations based on dietary preferences and allergens.

\- Add dishes to a cart.

\- Preview order totals and estimated delivery times.

\- Confirm orders before placing them.

\- Track and cancel eligible orders.





\## Application Screenshots



\### Home Page

!\[Twiggy Genie Home Page](docs/screenshots/home.png)



\### Genie Chat Interface

!\[Twiggy Genie Chat Interface](docs/screenshots/genie-chat.png)



\## Backend \& API Testing



Backend API testing screenshots:



!\[Backend API Testing 1](docs/screenshots/backend-api-1.png)



!\[Backend API Testing 2](docs/screenshots/backend-api-2.png)



!\[Backend API Testing 3](docs/screenshots/backend-api-3.png)



\## Technology Stack



| Component | Technology |

|---|---|

| Backend | Python, FastAPI |

| Frontend | React, Vite |

| Database | PostgreSQL |

| ORM | SQLAlchemy |

| Authentication | JWT |

| MCP Server | Python MCP SDK |

| API Communication | HTTP |

| Testing | Pytest and custom evaluation runner |



\## Architecture



```text

React Frontend

&#x20;     |

&#x20;     v

FastAPI Backend

&#x20;     |

&#x20;     +------ PostgreSQL Database

&#x20;     |

&#x20;     v

Authenticated MCP Client

&#x20;     |

&#x20;     v

Remote MCP Server

&#x20;     |

&#x20;     v

Commerce API

&#x20;     |

&#x20;     v

Restaurants, Menus, Cart and Orders

```



\## MCP Tools



The MCP server exposes eight tools:



1\. `search\_restaurants` – Search restaurants by city and cuisine.

2\. `get\_menu` – Retrieve a restaurant's menu.

3\. `add\_to\_cart` – Add dishes to the user's cart.

4\. `view\_cart` – View cart contents.

5\. `preview\_order` – Calculate order total and delivery estimate.

6\. `place\_order` – Place an order using a valid confirmation ID.

7\. `track\_order` – Track order status.

8\. `cancel\_order` – Cancel eligible orders.



\## Safety and Business Rules



\- User authentication and per-user cart/order isolation.

\- Dietary preference filtering.

\- Allergen exclusion checks.

\- Restaurant availability validation.

\- Order confirmation before placement.

\- Additional confirmation for orders exceeding ₹2,000.

\- Confirmation IDs are validated, expire, and can only be used once.

\- Restaurant descriptions are treated as untrusted data.

\- Delivery ETA is calculated using preparation time and estimated travel time.



\## Order Lifecycle



```text

PLACED

&#x20;  |

&#x20;  v

ACCEPTED

&#x20;  |

&#x20;  v

PREPARING

&#x20;  |

&#x20;  v

OUT\_FOR\_DELIVERY

&#x20;  |

&#x20;  v

DELIVERED

```



\## Dataset



The project uses a food-ordering dataset containing:



\- 120 restaurants

\- 3,000 dishes

\- 6 cities:

&#x20; - Bengaluru

&#x20; - Mumbai

&#x20; - Delhi

&#x20; - Hyderabad

&#x20; - Chennai

&#x20; - Pune



\## Project Structure



```text

Twiggy/

├── backend/

│   ├── app/

│   │   ├── models/

│   │   ├── routers/

│   │   ├── utils/

│   │   └── ...

│   ├── eval\_results/

│   ├── mcp\_server.py

│   ├── requirements.txt

│   └── ...

│

├── frontend/

│   ├── src/

│   ├── public/

│   ├── package.json

│   └── ...

│

├── dataset/

└── README.md

```



\## Local Setup



\### Prerequisites



\- Python 3.12

\- PostgreSQL

\- Node.js and npm



\### 1. Backend



Open PowerShell:



```powershell

cd C:\\Twiggy\\backend

```



Activate the project's virtual environment:



```powershell

C:\\Twiggy\\.venv\\Scripts\\Activate.ps1

```



Install dependencies:



```powershell

pip install -r requirements.txt

```



Configure the backend environment variables in `backend/.env`.



Start the FastAPI application:



```powershell

uvicorn app.main:app --reload --port 8080

```



\### 2. MCP Server



Open another PowerShell terminal:



```powershell

cd C:\\Twiggy\\backend

C:\\Twiggy\\.venv\\Scripts\\Activate.ps1

python mcp\_server.py

```



The MCP server runs on port `8001`.



\### 3. Frontend



Open another PowerShell terminal:



```powershell

cd C:\\Twiggy\\frontend

npm install

npm run dev

```



The Vite development server runs on port `5173`.



\## Evaluation Results



The custom evaluation runner tests Genie against 25 food-ordering scenarios.



Latest recorded evaluation:



| Metric | Result |

|---|---:|

| Total intents | 25 |

| Successful intents | 21 |

| Failed intents | 4 |

| Task success rate | 84% |

| Constraint checks passed | 91.49% |

| Average tool calls | 8.60 |

| Average latency | 10.414 seconds |

| Estimated model cost | $0.00 |



Run the evaluation:



```powershell

cd C:\\Twiggy\\backend

python -m app.eval\_runner --limit 25

```



The report is generated at:



```text

backend/eval\_results/evaluation\_report.json

```



\*\*Note:\*\* These are the latest recorded results, not a claim that every scenario passes. The current Genie implementation uses deterministic rule-based logic and does not make external LLM API calls.



\## API Documentation



Once the backend is running, FastAPI interactive API documentation is available at:



```text

http://127.0.0.1:8080/docs

```



\## Future Improvements



\- Integrate an LLM for more flexible conversational reasoning.

\- Improve restaurant and dish matching.

\- Complete streaming responses in the chat interface.

\- Improve evaluation coverage and resolve remaining failed scenarios.

\- Add production deployment and monitoring.



\## Project Goal



Build a conversational food-ordering assistant with secure user-specific access, reliable commerce operations, MCP tool integration, and strong dietary and order-confirmation safeguards.

