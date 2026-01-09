#!/bin/bash
set -e  # Exit on any error

echo "========================================="
echo "TVS Vote App - Production Build Script"
echo "========================================="

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Function to print colored output
print_step() {
    echo -e "\n${GREEN}>>> $1${NC}\n"
}

print_error() {
    echo -e "\n${RED}ERROR: $1${NC}\n"
}

# Get script directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# ==========================================
# FRONTEND - React Build
# ==========================================

print_step "Step 1: Building React frontend"
cd frontend_react

print_step "Installing Node.js dependencies"
npm ci || npm install

print_step "Building React for production"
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
# COPY BUILD TO BACKEND
# ==========================================

print_step "Step 2: Copying React build to backend"

BACKEND_FRONTEND_DIR="backend_py/frontend-build"
rm -rf "$BACKEND_FRONTEND_DIR"
mkdir -p "$BACKEND_FRONTEND_DIR"
cp -r frontend_react/build/* "$BACKEND_FRONTEND_DIR/"

echo -e "${GREEN}✓ React build copied to backend serving directory${NC}"

# ==========================================
# DOCKER BUILD
# ==========================================

print_step "Step 3: Building Docker image"

cd "$SCRIPT_DIR"

# Build Docker image
docker build -t tvs-vote-app:latest . || {
    print_error "Docker build failed"
    exit 1
}

echo -e "${GREEN}✓ Docker image built successfully: tvs-vote-app:latest${NC}"

# Show image info
docker images tvs-vote-app:latest

# ==========================================
# SUMMARY
# ==========================================

echo ""
echo "========================================="
echo -e "${GREEN}Build Complete!${NC}"
echo "========================================="
echo ""
echo "Summary:"
echo "  ✓ React build successful"
echo "  ✓ Production files ready in backend_py/frontend-build/"
echo "  ✓ Docker image built: tvs-vote-app:latest"
echo ""
echo "Next steps:"
echo "  - Run container: docker run -p 8000:8000 tvs-vote-app:latest"
echo "  - Or with custom port: docker run -e PORT=80 -p 80:80 tvs-vote-app:latest"
echo ""
