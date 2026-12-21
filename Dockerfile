FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=3 STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
WORKDIR /project
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements.txt 'psycopg[binary]==3.3.10'
RUN useradd -m analyst
COPY --chown=analyst:analyst . .
USER analyst
EXPOSE 8000 8501
CMD ["python","-m","uvicorn","api:app","--host","0.0.0.0","--port","8000"]
