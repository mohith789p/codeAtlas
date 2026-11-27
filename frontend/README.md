# CodeAtlas Frontend

## Overview

The CodeAtlas frontend is a React + TypeScript + Vite web application for indexing GitHub repositories and chatting with an AI assistant that provides grounded, clickable code citations.

## Tech Stack

- **Framework:** React 19, TypeScript
- **Build Tool:** Vite 8
- **Styling:** Tailwind CSS v4 (`@tailwindcss/vite`), custom CSS
- **Markdown & Icons:** `react-markdown`, `remark-gfm`, `lucide-react`
- **Linting:** ESLint 10, `typescript-eslint`
- **Container Runtime:** Nginx 1.27 (in Docker)

## Project Structure

```text
frontend/
├── public/                 # Static assets (favicon.svg)
├── src/
│   ├── api/                # HTTP clients (client.ts, indexing.ts, chat.ts)
│   ├── components/         # UI components (UrlInterface, ChatInterface, chat/*)
│   ├── hooks/              # Custom hooks (useUrlIndexing.ts, useChatSession.ts)
│   ├── styles/             # Component and global stylesheets
│   ├── utils/              # URL validation and chat formatting helpers
│   ├── App.tsx             # Root application component
│   ├── index.css           # Tailwind CSS entry
│   └── main.tsx            # React DOM entry point
├── .env.example            # Environment variable template
├── Dockerfile              # Multi-stage Node build + Nginx runtime
├── eslint.config.js        # ESLint configuration
├── index.html              # HTML entry point
├── package.json            # Dependencies and npm scripts
├── tsconfig.json           # TypeScript configuration
└── vite.config.ts          # Vite configuration
```

## Installation

Install dependencies from the `frontend/` directory:

```powershell
npm install
```

## Environment Variables

Copy `.env.example` to `.env` if you need to override the backend API URL for local development:

```powershell
Copy-Item .env.example .env
```

| Variable | Description | Default |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | Base URL of the CodeAtlas backend API | `http://localhost:8000` |

## Running the Development Server

Start the Vite development server:

```powershell
npm run dev
```

You can also run ESLint to check code quality:

```powershell
npm run lint
```

## Production Build

Type-check and build the production bundle into `dist/`:

```powershell
npm run build
```

Preview the production build locally:

```powershell
npm run preview
```

When running via Docker (`docker compose up -d --build` from the repository root), Nginx serves the built `dist/` bundle on port `5173` (`80` inside the container).
