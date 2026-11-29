import pdfmuse
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from dotenv import load_dotenv
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams
import os

load_dotenv()

data = open("js_interview.pdf", "rb").read()

text = pdfmuse.to_text(data)

text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
chunked_text = text_splitter.split_text(text)

qdrant_client = QdrantClient(url='http://localhost:6333')

collection_name = "js_interview"

if not qdrant_client.collection_exists(collection_name):
    qdrant_client.create_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(size=3072, distance=Distance.COSINE),
    )
    
    
embeddings = OpenAIEmbeddings(model="text-embedding-3-large")

vector_store = QdrantVectorStore(
    client=qdrant_client,
    collection_name=collection_name,
    embedding=embeddings,
)


metadatas = [{"source": "js_interview.pdf", "chunk_index": i} for i in range(len(chunked_text))]
vector_store.add_texts(chunked_text, metadatas=metadatas)