#!/bin/bash
# Test script to verify Docker can connect to host services

echo "Testing Docker host connectivity..."
echo ""

# Detect platform
if [[ "$OSTYPE" == "darwin"* ]] || [[ "$OSTYPE" == "msys" ]]; then
    PLATFORM="mac_windows"
    HOST="host.docker.internal"
    ENV_FILE=".env.docker"
    echo "Platform: Mac/Windows (detected)"
elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
    PLATFORM="linux"
    HOST="172.17.0.1"
    ENV_FILE=".env.docker.linux"
    echo "Platform: Linux (detected)"
else
    echo "Unknown platform: $OSTYPE"
    exit 1
fi

echo "Using env file: $ENV_FILE"
echo "Using host: $HOST"
echo ""

# Test PostgreSQL connectivity
echo "Testing PostgreSQL on $HOST:5432..."
if nc -z -w2 $HOST 5432 2>/dev/null; then
    echo "✓ PostgreSQL is accessible"
else
    echo "✗ PostgreSQL is NOT accessible"
    echo "  Make sure PostgreSQL is running and accepting connections"
    if [[ "$PLATFORM" == "linux" ]]; then
        echo "  You may need to configure PostgreSQL to listen on 0.0.0.0"
        echo "  Check /etc/postgresql/*/main/postgresql.conf"
    fi
fi
echo ""

# Test if Docker can actually resolve the host
echo "Testing if Docker can resolve host..."
docker run --rm alpine ping -c 1 $HOST >/dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "✓ Docker can resolve $HOST"
else
    echo "✗ Docker cannot resolve $HOST"
    if [[ "$PLATFORM" == "linux" ]]; then
        echo "  Try using --add-host=host.docker.internal:host-gateway"
    fi
fi
echo ""

# Test if env file exists
echo "Checking environment file..."
if [ -f "$ENV_FILE" ]; then
    echo "✓ $ENV_FILE exists"

    # Show database URL (masked password)
    DB_URL=$(grep DATABASE_URL "$ENV_FILE" | head -1 | sed 's/:[^:@]*@/:****@/')
    echo "  $DB_URL"
else
    echo "✗ $ENV_FILE not found"
    echo "  Create this file based on .env.docker or .env.docker.linux"
fi
echo ""

# Show recommended docker run command
echo "Recommended docker run command:"
echo "================================"
if [[ "$PLATFORM" == "linux" ]]; then
    echo "# Option 1: Bridge network"
    echo "docker run -d --name tvs-vote-backend -p 8000:8000 --env-file $ENV_FILE tvs-vote-backend"
    echo ""
    echo "# Option 2: Host network (simpler, uses localhost)"
    echo "docker run -d --name tvs-vote-backend --network host --env-file .env.local tvs-vote-backend"
else
    echo "docker run -d --name tvs-vote-backend -p 8000:8000 --env-file $ENV_FILE tvs-vote-backend"
fi
echo ""

echo "Done! If all tests passed, you're ready to run the container."
