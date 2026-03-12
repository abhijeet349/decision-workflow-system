#!/bin/bash
echo "================================================"
echo "  Decision Workflow System - Running Tests"
echo "================================================"
echo ""

cd "$(dirname "$0")/.."
python -m pytest tests/ -v --tb=short --cov=app --cov-report=term-missing
