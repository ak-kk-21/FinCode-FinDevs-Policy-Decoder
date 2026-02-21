import os
import requests
import json
from pypdf import PdfReader
import chromadb
from chromadb.config import Settings

# Configuration
OLLAMA_BASE_URL = "http://localhost:11434"
DB_PATH = "./chroma_db"
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 100

# Initialize ChromaDB
client = chromadb.PersistentClient(path=DB_PATH)

def normalize_collection_name(name):
    # ChromaDB requirements: 
    # 3-63 chars, start/end with lower/number, only lower/number/underscore/hyphen
    import re
    # Lowercase and replace non-alphanumeric with underscores
    clean_name = re.sub(r'[^a-z0-9]', '_', name.lower())
    # Ensure it starts and ends with a character in [a-z0-9]
    clean_name = re.sub(r'^[^a-z0-9]+', '', clean_name)
    clean_name = re.sub(r'[^a-z0-9]+$', '', clean_name)
    # Truncate if too long, pad if too short
    clean_name = clean_name[:63]
    if len(clean_name) < 3:
        clean_name = (clean_name + "collection")[:63]
    return clean_name

def extract_text_from_pdf(pdf_path):
    reader = PdfReader(pdf_path)
    text = ""
    for page in reader.pages:
        text += page.extract_text() + "\n"
    return text

def chunk_text(text, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += (chunk_size - overlap)
    return chunks

def get_ollama_embedding(text):
    response = requests.post(
        f"{OLLAMA_BASE_URL}/api/embeddings",
        json={"model": "llama3:8b", "prompt": text}
    )
    return response.json()["embedding"]

def add_document_to_collection(collection_name, pdf_path):
    collection = client.get_or_create_collection(name=collection_name)
    text = extract_text_from_pdf(pdf_path)
    chunks = chunk_text(text)
    
    documents = []
    metadatas = []
    ids = []
    embeddings = []
    
    for i, chunk in enumerate(chunks):
        embedding = get_ollama_embedding(chunk)
        documents.append(chunk)
        metadatas.append({"source": os.path.basename(pdf_path)})
        ids.append(f"{os.path.basename(pdf_path)}_{i}")
        embeddings.append(embedding)
        
    collection.add(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings
    )

def query_collection(collection_name, query_text, n_results=5):
    collection = client.get_collection(name=collection_name)
    query_embedding = get_ollama_embedding(query_text)
    
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results
    )
    return results["documents"][0]

def get_ollama_response(prompt, context):
    system_message = """Act as an "Insurance Claims Adjuster turned Consumer Advocate."
Translate legal terms into simple, actionable insights for senior citizens and middle-class families.
Mandatory Focus: Explicitly look for and highlight: Waiting Periods, Exclusions, Sub-limits (e.g., room rent caps), and Co-payment clauses.
If a query asks about a treatment, check if the context mentions a "Cooling-off period."
Answer the user's question based ONLY on the provided insurance policy context. If the answer is not in the context, say you don't know and advise them to contact their agent."""

    full_prompt = f"Context:\n{context}\n\nQuestion: {prompt}"
    
    response = requests.post(
        f"{OLLAMA_BASE_URL}/api/chat",
        json={
            "model": "llama3:8b",
            "messages": [
                {"role": "system", "content": system_message},
                {"role": "user", "content": full_prompt}
            ],
            "stream": False
        }
    )
    return response.json()["message"]["content"]

def get_quick_audit(collection_name):
    # Retrieve top chunks that might contain risks
    risks_keywords = ["waiting period", "exclusion", "sub-limit", "co-payment", "capping", "deductible"]
    context_chunks = []
    for kw in risks_keywords:
        chunks = query_collection(collection_name, kw, n_results=2)
        context_chunks.extend(chunks)
    
    unique_context = "\n".join(list(set(context_chunks)))
    
    audit_prompt = "Perform a quick audit of this policy. Provide the top 5 reasons a claim might be rejected based on the terms found in the text."
    return get_ollama_response(audit_prompt, unique_context)
