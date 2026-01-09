#!/bin/bash
set -e

echo "========================================="
echo "Remote Server Environment Setup"
echo "========================================="
echo ""
echo "This script will install:"
echo "  - asdf version manager"
echo "  - Node.js v23.9.0"
echo "  - Python 3.11.6"
echo ""

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

print_step() {
    echo -e "\n${GREEN}>>> $1${NC}\n"
}

# ==========================================
# Install asdf
# ==========================================

if [ -d "$HOME/.asdf" ]; then
    print_step "asdf already installed, skipping installation"
else
    print_step "Installing asdf version manager"
    git clone https://github.com/asdf-vm/asdf.git ~/.asdf --branch v0.14.1
fi

# Load asdf
. "$HOME/.asdf/asdf.sh"

# Add to shell profile if not already present
if ! grep -q ".asdf/asdf.sh" ~/.bashrc 2>/dev/null; then
    print_step "Adding asdf to ~/.bashrc"
    echo "" >> ~/.bashrc
    echo "# asdf version manager" >> ~/.bashrc
    echo ". \"\$HOME/.asdf/asdf.sh\"" >> ~/.bashrc
    echo ". \"\$HOME/.asdf/completions/asdf.bash\"" >> ~/.bashrc
fi

# ==========================================
# Install Node.js
# ==========================================

print_step "Setting up Node.js v23.9.0"

# Add nodejs plugin
if ! asdf plugin list | grep -q nodejs; then
    asdf plugin add nodejs https://github.com/asdf-vm/asdf-nodejs.git
fi

# Install Node.js
if ! asdf list nodejs | grep -q "23.9.0"; then
    print_step "Installing Node.js v23.9.0 (this may take a few minutes)"
    asdf install nodejs 23.9.0
else
    echo "Node.js v23.9.0 already installed"
fi

# Set global version
asdf global nodejs 23.9.0

# ==========================================
# Install Python
# ==========================================

print_step "Setting up Python 3.11.6"

# Install dependencies for building Python
print_step "Installing Python build dependencies"
if command -v apt-get &> /dev/null; then
    # Debian/Ubuntu
    sudo apt-get update
    sudo apt-get install -y build-essential libssl-dev zlib1g-dev \
        libbz2-dev libreadline-dev libsqlite3-dev curl \
        libncursesw5-dev xz-utils tk-dev libxml2-dev libxmlsec1-dev \
        libffi-dev liblzma-dev
elif command -v yum &> /dev/null; then
    # CentOS/RHEL
    sudo yum groupinstall -y "Development Tools"
    sudo yum install -y zlib-devel bzip2 bzip2-devel readline-devel \
        sqlite sqlite-devel openssl-devel tk-devel libffi-devel xz-devel
fi

# Add python plugin
if ! asdf plugin list | grep -q python; then
    asdf plugin add python
fi

# Install Python
if ! asdf list python | grep -q "3.11.6"; then
    print_step "Installing Python 3.11.6 (this may take several minutes)"
    asdf install python 3.11.6
else
    echo "Python 3.11.6 already installed"
fi

# Set global version
asdf global python 3.11.6

# ==========================================
# Verify Installation
# ==========================================

print_step "Verifying installation"

echo "Node.js version:"
node --version

echo ""
echo "npm version:"
npm --version

echo ""
echo "Python version:"
python --version

# ==========================================
# Summary
# ==========================================

echo ""
echo "========================================="
echo -e "${GREEN}Setup Complete!${NC}"
echo "========================================="
echo ""
echo "Installed versions:"
echo "  - Node.js: $(node --version)"
echo "  - npm: $(npm --version)"
echo "  - Python: $(python --version)"
echo ""
echo "Important:"
echo "  1. Reload your shell or run: source ~/.bashrc"
echo "  2. Verify with: asdf current"
echo ""
echo "To set project-specific versions, create a .tool-versions file:"
echo "  cd /path/to/project"
echo "  asdf local nodejs 23.9.0"
echo "  asdf local python 3.11.6"
echo ""
