# votesys.io

A React-based voting application with pluggable authentication. Built with Vite for fast development and optimized builds.

## Features

- Pluggable authentication system (Keycloak or NoAuth for development)
- Clean, modern UI with Tailwind CSS
- Fast development with Vite and HMR
- Simple voting interface with real-time feedback

## Quick Start

1. **Install dependencies**
   ```bash
   npm install
   ```

2. **Configure environment**
   ```bash
   cp .env.example .env
   ```

3. **Start development server**
   ```bash
   npm run dev
   ```

The app will open at [http://localhost:3000](http://localhost:3000)

## Available Scripts

### `npm run dev`

Runs the app in development mode using Vite.
The page will reload when you make changes.

### `npm run build`

Builds the app for production to the `build` folder.
Optimizes the build for best performance.

### `npm run preview`

Preview the production build locally.

## Authentication Configuration

The app supports two authentication modes:

### Development Mode (NoAuth)

For local development without a Keycloak server:

```bash
# In .env file
VITE_USE_AUTH=false
```

This uses a mock authentication provider that automatically logs in as a test user.

### Production Mode (Keycloak)

For production with Keycloak authentication:

```bash
# In .env file
VITE_USE_AUTH=true
```

**Keycloak Configuration:**
- URL: `http://localhost:8080`
- Realm: `tfs_user`
- Client ID: `tfs_user_web_app`

## Environment Variables

Create a `.env` file in the root directory:

```bash
# Auth mode (true = Keycloak, false = NoAuth)
VITE_USE_AUTH=false

# Backend API URL
VITE_BACKEND_URL=http://localhost:8000
```

## Project Structure

```
src/
├── auth/                    # Authentication abstraction layer
│   ├── AuthContext.jsx      # Auth context and hooks
│   ├── KeycloakAuthProvider.jsx  # Keycloak implementation
│   ├── NoAuthProvider.jsx   # Mock auth for development
│   └── index.js            # Provider selector
├── pages/
│   └── Dashboard.jsx        # Main dashboard page
├── App.jsx                  # Main app component
└── main.jsx                 # App entry point
```

## Tech Stack

- **React** 19.0.0
- **Vite** 6.0.1
- **Keycloak JS** 26.0.7
- **Tailwind CSS** (utility classes)
- **Lucide React** (icons)

## Adding a New Auth Provider

1. Create a new provider in `src/auth/` that implements the auth interface
2. Export it from `src/auth/index.js`
3. Update the provider selector logic

The auth interface requires:
- `authenticated`: boolean
- `loading`: boolean
- `user`: object
- `login()`: function
- `logout()`: function
- `getToken()`: function
- `getUserInfo()`: function

## Learn More

- [Vite Documentation](https://vite.dev/)
- [React Documentation](https://react.dev/)
- [Keycloak JS Adapter](https://www.keycloak.org/docs/latest/securing_apps/#_javascript_adapter)
