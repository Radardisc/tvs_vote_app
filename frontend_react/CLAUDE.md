# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a React-based voting application frontend with pluggable authentication. The app allows authenticated users to select from predefined options and submit their choices to a backend API.

## Build & Development Commands

- **Start development server**: `npm run dev` - Runs Vite dev server on http://localhost:3000
- **Build for production**: `npm run build` - Creates optimized production build in `build/` folder
- **Preview production build**: `npm run preview` - Preview production build locally

## Architecture

### Build System

The project uses **Vite** as the build tool (migrated from Create React App):
- **Config**: `vite.config.js`
- **Entry point**: `src/main.jsx`
- **HTML**: `index.html` (in root, not public/)
- **Dev server**: Port 3000 by default
- **Build output**: `build/` directory

### Authentication Architecture (Plugin-based)

The app uses a **pluggable authentication system** that supports multiple auth providers:

#### Auth Providers

1. **KeycloakAuthProvider** (`src/auth/KeycloakAuthProvider.jsx`)
   - Production authentication using Keycloak
   - **Keycloak URL**: `http://localhost:8080`
   - **Realm**: `tfs_user`
   - **Client ID**: `tfs_user_web_app`
   - **PKCE Method**: S256
   - **SSO Mode**: `check-sso`

2. **NoAuthProvider** (`src/auth/NoAuthProvider.jsx`)
   - Development/mock authentication
   - Automatically authenticates as a test user
   - No Keycloak server required
   - Returns mock token for API calls

#### Configuration

Auth provider is selected via `.env` file:
```
VITE_USE_AUTH=false  # Use NoAuthProvider (development)
VITE_USE_AUTH=true   # Use KeycloakAuthProvider (production)
```

#### Auth Context API

All auth providers implement a common interface (`src/auth/AuthContext.jsx`):
- `authenticated`: Boolean - auth status
- `loading`: Boolean - initialization state
- `user`: Object - user info (username, email, name)
- `login()`: Function - trigger login
- `logout()`: Function - trigger logout
- `getToken()`: Function - get auth token for API calls
- `getUserInfo()`: Function - get user information

#### Usage in Components

```javascript
import { useAuth } from '../auth';

const MyComponent = () => {
  const { user, logout, getToken } = useAuth();
  // Use auth methods...
};
```

### Backend Integration

- **Backend URL**: Configured via `VITE_BACKEND_URL` in `.env` (default: `http://localhost:8000`)
- **API Endpoint**: POST request to backend with Bearer token authentication
- **Request Format**: JSON body with `{ option: selectedOption }`
- **Headers**: Includes `Authorization: Bearer ${token}` and `Content-Type: application/json`

### Component Structure

- **src/App.jsx**: Main app component with AuthProvider wrapper
- **src/pages/Dashboard.jsx**: Main dashboard page with option selection form
- **src/auth/**: Authentication abstraction layer
  - `AuthContext.jsx`: Auth context and hook
  - `KeycloakAuthProvider.jsx`: Keycloak implementation
  - `NoAuthProvider.jsx`: Mock auth implementation
  - `index.js`: Provider selector and exports

### State Management

Uses React hooks for state (no external state management library):
- Auth state managed by AuthProvider
- Component-level state for form and UI state

### UI Framework

- **Icons**: lucide-react (`AlertCircle`, `CheckCircle`)
- **Styling**: Tailwind CSS utility classes (not configured via standard setup, classes used directly)
- **Layout**: Centered card-based design with responsive max-width

### Important Files

- **src/App.jsx**: Main application wrapper with auth provider
- **src/main.jsx**: React app entry point (Vite)
- **src/pages/Dashboard.jsx**: Dashboard page with voting form
- **src/auth/**: Authentication abstraction layer
- **vite.config.js**: Vite configuration
- **index.html**: HTML template (in root directory)
- **.env**: Environment configuration

## Development Notes

- The project uses **Vite** for fast development and optimized builds
- React version: 19.0.0 (latest major version)
- Use **NoAuthProvider** for development without Keycloak server
- Use **KeycloakAuthProvider** for production with Keycloak
- Backend URL and auth mode are configurable via environment variables
- Error handling includes both network errors and HTTP error responses
