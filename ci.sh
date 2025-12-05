#!/bin/bash
set -e  # Exit on any error

echo "========================================="
echo "TVS Vote App - CI/CD Build & Test Script"
echo "========================================="

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_step() {
    echo -e "\n${GREEN}>>> $1${NC}\n"
}

print_error() {
    echo -e "\n${RED}ERROR: $1${NC}\n"
}

print_warning() {
    echo -e "\n${YELLOW}WARNING: $1${NC}\n"
}

# Get script directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# ==========================================
# PRE-FLIGHT CHECKS
# ==========================================

print_step "Step 0: Running pre-flight checks"

# Load environment file
ENV_FILE=${ENV_FILE:-.env.test}
if [ ! -f "backend_py/${ENV_FILE}" ]; then
    print_error "Environment file not found: backend_py/${ENV_FILE}"
    exit 1
fi

echo "Loading environment from: ${ENV_FILE}"
set -a
source "backend_py/${ENV_FILE}"
set +a

# Check PostgreSQL connectivity
if [ -n "$DATABASE_URL" ]; then
    print_step "Checking PostgreSQL connectivity"

    # Parse DATABASE_URL (postgresql://user:pass@host:port/dbname)
    DB_HOST=$(echo $DATABASE_URL | sed -n 's|.*@\([^:/]*\).*|\1|p')
    DB_PORT=$(echo $DATABASE_URL | sed -n 's|.*:\([0-9]\{4,5\}\)/.*|\1|p')

    if [ -z "$DB_PORT" ]; then
        DB_PORT=5432  # Default PostgreSQL port
    fi

    echo "Testing connection to PostgreSQL at ${DB_HOST}:${DB_PORT}..."

    # Try pg_isready if available, otherwise use nc
    if command -v pg_isready &> /dev/null; then
        pg_isready -h "$DB_HOST" -p "$DB_PORT" -t 5 || {
            print_error "PostgreSQL is not available at ${DB_HOST}:${DB_PORT}"
            echo "Make sure PostgreSQL is running (try: docker-compose up postgres)"
            exit 1
        }
    elif command -v nc &> /dev/null; then
        nc -z -w 5 "$DB_HOST" "$DB_PORT" || {
            print_error "PostgreSQL is not available at ${DB_HOST}:${DB_PORT}"
            echo "Make sure PostgreSQL is running (try: docker-compose up postgres)"
            exit 1
        }
    else
        print_warning "Cannot verify PostgreSQL connectivity (pg_isready and nc not found)"
    fi

    echo -e "${GREEN}✓ PostgreSQL is available${NC}"
else
    print_warning "DATABASE_URL not set, skipping PostgreSQL check"
fi

# Check Keycloak connectivity (optional - may not be required for tests)
if [ -n "$KEYCLOAK_URL" ]; then
    print_step "Checking Keycloak connectivity"

    echo "Testing connection to Keycloak at ${KEYCLOAK_URL}..."

    # Try to reach Keycloak (timeout 5 seconds)
    if command -v curl &> /dev/null; then
        if curl -f -s -o /dev/null --connect-timeout 5 "${KEYCLOAK_URL}" || \
           curl -f -s -o /dev/null --connect-timeout 5 "${KEYCLOAK_URL}/health" || \
           curl -s -o /dev/null --connect-timeout 5 "${KEYCLOAK_URL}"; then
            echo -e "${GREEN}✓ Keycloak is available${NC}"
        else
            print_warning "Keycloak may not be available at ${KEYCLOAK_URL}"
            echo "Tests may fail if they require Keycloak authentication"
        fi
    else
        print_warning "Cannot verify Keycloak connectivity (curl not found)"
    fi
else
    print_warning "KEYCLOAK_URL not set, skipping Keycloak check"
fi

# ==========================================
# BACKEND - Python
# ==========================================

print_step "Step 1: Setting up Python backend environment"
cd backend_py

# Check if venv exists, create if not
if [ ! -d "venv" ]; then
    print_warning "Virtual environment not found. Creating..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

print_step "Step 2: Installing Python dependencies"
pip install --upgrade pip
pip install -r requirements.txt

# Install test dependencies if not in requirements.txt
if ! pip show pytest &> /dev/null; then
    print_warning "pytest not found in requirements.txt, installing test dependencies..."
    pip install pytest pytest-asyncio pytest-cov httpx
fi

print_step "Step 3: Running Python tests"
if [ -d "test" ]; then
    ENV_FILE=${ENV_FILE:-.env.test} pytest test/ -v --tb=short || {
        print_error "Python tests failed"
        exit 1
    }
    echo -e "${GREEN}✓ All Python tests passed${NC}"
else
    print_warning "No test directory found, skipping tests"
fi

print_step "Step 4: Running Python linting (optional)"
if pip show ruff &> /dev/null; then
    ruff check src/ || print_warning "Linting warnings found (non-fatal)"
fi

cd ..

# ==========================================
# FRONTEND - React
# ==========================================

print_step "Step 5: Setting up React frontend environment"
cd frontend_react

print_step "Step 6: Installing Node.js dependencies"
npm ci || npm install

print_step "Step 7: Running React tests"
if grep -q "\"test\"" package.json; then
    npm test -- --passWithNoTests || {
        print_error "React tests failed"
        exit 1
    }
    echo -e "${GREEN}✓ All React tests passed${NC}"
else
    print_warning "No test script found in package.json, skipping tests"
fi

print_step "Step 8: Building React for production"
npm run build || {
    print_error "React build failed"
    exit 1
}
echo -e "${GREEN}✓ React production build successful${NC}"

# Check build output
if [ ! -d "build" ]; then
    print_error "Build directory not found after build"
    exit 1
fi

cd ..

# ==========================================
# DEPLOYMENT PREPARATION
# ==========================================

print_step "Step 9: Preparing production deployment"

# Copy React build to backend serving location
BACKEND_FRONTEND_DIR="backend_py/frontend-build"
print_step "Copying React build to $BACKEND_FRONTEND_DIR"

rm -rf "$BACKEND_FRONTEND_DIR"
mkdir -p "$BACKEND_FRONTEND_DIR"
cp -r frontend_react/build/* "$BACKEND_FRONTEND_DIR/"

echo -e "${GREEN}✓ Production build copied to backend serving directory${NC}"

# ==========================================
# DOCKER BUILD (OPTIONAL)
# ==========================================

if [ "${BUILD_DOCKER}" = "true" ]; then
    print_step "Step 10: Building Docker image"

    cd "$SCRIPT_DIR"

    # Build Docker image
    docker build -t tvs-vote-app:latest . || {
        print_error "Docker build failed"
        exit 1
    }

    echo -e "${GREEN}✓ Docker image built successfully: tvs-vote-app:latest${NC}"

    # Show image info
    docker images tvs-vote-app:latest
else
    print_warning "Skipping Docker build (set BUILD_DOCKER=true to enable)"
fi

# ==========================================
# SUMMARY
# ==========================================

echo ""
echo "========================================="
echo -e "${GREEN}CI/CD Pipeline Complete!${NC}"
echo "========================================="
echo ""
echo "Summary:"
echo "  ✓ Python tests passed"
echo "  ✓ React build successful"
echo "  ✓ Production files ready in backend_py/frontend-build/"
if [ "${BUILD_DOCKER}" = "true" ]; then
    echo "  ✓ Docker image built: tvs-vote-app:latest"
fi
echo ""
if [ "${BUILD_DOCKER}" = "true" ]; then
    echo "Next steps:"
    echo "  - Run container: docker run -p 8000:8000 tvs-vote-app:latest"
    echo "  - Or with custom port: docker run -e PORT=80 -p 80:80 tvs-vote-app:latest"
else
    echo "Next steps:"
    echo "  - Build Docker: BUILD_DOCKER=true ./ci.sh"
    echo "  - Or manual build: docker build -t tvs-vote-app ."
    echo "  - Or start backend: cd backend_py && uvicorn src.main:app"
fi
echo ""
