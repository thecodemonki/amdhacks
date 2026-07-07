# Base Python image
FROM python:3.11-slim

# Install system dependencies for OpenCV and audio processing (librosa)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsndfile1 \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Upgrade pip
RUN pip install --no-cache-dir --upgrade pip

# Copy and install dependencies
COPY requirements.txt .

# DEFAULT: Installs standard PyTorch (running on CPU/macOS/Linux)
RUN pip install --no-cache-dir -r requirements.txt

# ROCm OPTION (For AMD Developer Cloud / AMD ROCm GPU Acceleration):
# If deploying to AMD GPU nodes, uncomment the line below to install ROCm-enabled PyTorch instead:
# RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/rocm6.0 && pip install --no-cache-dir -r requirements.txt

# Copy backend code
COPY . .

# Expose FastAPI port
EXPOSE 8000

# Start FastAPI server
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
