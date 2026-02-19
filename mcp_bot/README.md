# Homelead Chat Bot

HomeLead AI Chatbot is a multi-tenant, production-ready real-estate assistant that combines conversational AI with live business data. End users can ask natural language questions (“Hi, how many active leads do we have?”) or structured queries (“Show me 3-bed apartments in Mumbai under ₹1 Cr”) and get instant, context-aware answers scoped to their own tenant data.

---

## Table of Contents

- [Features](#features)  
- [Architecture](#architecture)  
- [Getting Started](#getting-started)  
  - [Prerequisites](#prerequisites)  
  - [Installation](#installation)  
  - [Configuration](#configuration)  
- [Usage](#usage)  
- [Development](#development)  
- [Contributing](#contributing)  
- [License](#license)  

---

## Features

- **Natural Conversation**  
  Handles greetings, small talk, and follow-ups intelligently.

- **Data-Driven Responses**  
  Routes business data queries into function-calling pipelines (`find`, `count`, `aggregate`, `search`).

- **Multi-Tenant Isolation**  
  Every chat is scoped by `company_id`, ensuring strict data separation.

- **Smart Summaries**  
  Aggregates raw data into concise 4–6 line summaries.

- **Real-Time Streaming**  
  Uses Socket.IO for live, interactive user experiences.

- **Production-Grade Hardening**  
  Comprehensive error handling, logging (with redaction), telemetry, timeouts & retries.

---

## Architecture

```text
Frontend (HTML/JS)
       ↓ WebSocket/HTTP
FastAPI + Socket.IO (app.py)
       ↓ JSON-RPC / EJSON
RPC Server (src/server.py)
       ↓ MongoDB queries
Session & Tools (src/session.py + tools/*.py)
       ↓
   MongoDB Atlas
