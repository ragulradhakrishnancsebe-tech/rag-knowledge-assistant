from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import shutil
import os
import time
from collections import deque
import json

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from langchain_groq import ChatGroq
from langchain_core.output_parsers import StrOutputParser

# -------------------- ENV & APP --------------------
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY not found in environment variables.")

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_FOLDER = "uploads"
CHROMA_BASE_FOLDER = "chroma_db"
ACTIVE_DB_FILE = "active_chroma.json"  # store latest folder path
COLLECTION_NAME = "rag_collection"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(CHROMA_BASE_FOLDER, exist_ok=True)

conversation_memory = deque(maxlen=3)
embedding_model = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")


# -------------------- UPLOAD PDF --------------------
@app.post("/upload/")
async def upload_pdf(file: UploadFile = File(...)):
    try:
        # --- 1️⃣ Delete old PDFs ---
        for f in os.listdir(UPLOAD_FOLDER):
            try:
                os.remove(os.path.join(UPLOAD_FOLDER, f))
            except Exception as e:
                print(f"Warning: Could not delete PDF {f}: {e}")

        # --- 2️⃣ Save new PDF ---
        file_path = os.path.join(UPLOAD_FOLDER, file.filename)
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # --- 3️⃣ Create unique Chroma folder for this PDF ---
        timestamp = int(time.time())
        chroma_folder = os.path.join(CHROMA_BASE_FOLDER, f"chroma_{timestamp}")
        os.makedirs(chroma_folder, exist_ok=True)

        # --- 4️⃣ Load PDF and split text ---
        loader = PyPDFLoader(file_path)
        documents = loader.load()
        text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=100)
        texts = text_splitter.split_documents(documents)

        # --- 5️⃣ Save embeddings to new Chroma folder ---
        Chroma.from_documents(
            documents=texts,
            embedding=embedding_model,
            persist_directory=chroma_folder,
            collection_name=COLLECTION_NAME
        )

        # --- 6️⃣ Update active folder file ---
        with open(ACTIVE_DB_FILE, "w") as f:
            json.dump({"active_folder": chroma_folder}, f)

        # --- 7️⃣ Clear conversation memory ---
        conversation_memory.clear()

        return {"message": "PDF uploaded and processed successfully!"}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# -------------------- ASK QUESTION --------------------
@app.post("/ask/")
async def ask_question(question: str = Form(...)):
    try:
        # --- 1️⃣ Read latest active folder ---
        if not os.path.exists(ACTIVE_DB_FILE):
            return {"answer": "No PDF uploaded yet."}

        with open(ACTIVE_DB_FILE, "r") as f:
            active_data = json.load(f)
        active_folder = active_data.get("active_folder")
        if not active_folder or not os.path.exists(active_folder):
            return {"answer": "Active PDF database not found."}

        # --- 2️⃣ Load Chroma vectorstore ---
        vectorstore = Chroma(
            persist_directory=active_folder,
            embedding_function=embedding_model,
            collection_name=COLLECTION_NAME
        )

        docs = vectorstore.max_marginal_relevance_search(question, k=5, fetch_k=10)
        if not docs:
            return {"answer": "No relevant documents found. Please upload a PDF first."}

        context = "\n\n".join([doc.page_content for doc in docs])

        # --- 3️⃣ Build memory context ---
        memory_text = ""
        for q, a in conversation_memory:
            memory_text += f"User: {q}\nAssistant: {a}\n\n"

        # --- 4️⃣ ChatGroq LLM ---
        llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0, api_key=GROQ_API_KEY)

        prompt = f"""
You are a strict document assistant.

Formatting Rules:
- Use clean markdown formatting.
- Use bullet points (-) for lists.
- Use **bold** for important terms.
- Keep answer structured and readable.
- Do NOT add extra information.
- If not found, say: Not available in document.

Previous Conversations:
{memory_text}

Document Content:
{context}

Current Question:
{question}
"""

        parser = StrOutputParser()
        chain = llm | parser
        answer = chain.invoke(prompt)

        conversation_memory.append((question, answer))

        return {"answer": answer}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))