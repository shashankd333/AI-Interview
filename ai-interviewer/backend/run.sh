#!/bin/bash
# Simple run script for AI Interview Application

echo "=========================================="
echo "  AI Interview Application - Run Script"
echo "=========================================="
echo ""

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running!"
    echo "Please start Docker Desktop first."
    exit 1
fi

echo "✅ Docker is running"
echo ""

# Navigate to backend directory
cd "$(dirname "$0")"

# Start the application
echo "🚀 Starting application..."
docker-compose up -d

# Wait for containers to start
sleep 10

# Show status
echo ""
echo "=========================================="
echo "  Container Status"
echo "=========================================="
docker-compose ps

echo ""
echo "=========================================="
echo "  Access Points"
echo "=========================================="
echo "  API Documentation: http://localhost/docs"
echo "  API Base URL:      http://localhost/api/v1/"
echo ""

# Show logs
echo "To view logs, run:"
echo "  docker-compose logs -f backend"
echo ""

# Check DDL_AUTO
echo "To check database tables:"
echo "  docker-compose exec backend python -m app.db.db_manager tables"
echo ""

