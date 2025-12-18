# chatbot-rag

Run below command to download reranker model
uv run hf download BAAI/bge-reranker-v2-m3

Run below command to activate virtual environment
vim ~/.bashrc
source  /home/ravi/Documents/py-uv-venv3137/bin/activate
export UV_PROJECT_ENVIRONMENT=/home/ravi/Documents/py-uv-venv3137

Run below command to install dependencies
uv sync

Run below command to start backend
uv run src/main.py

Run below command to start frontend
streamlit run frontend.py
