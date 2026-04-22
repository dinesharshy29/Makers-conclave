FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project
COPY . .

# Validate environment loads
RUN python -c "from my_env import InsiderThreatEnv; print('Environment OK')"

# Default: run dry-run test
CMD ["python", "inference.py"]
