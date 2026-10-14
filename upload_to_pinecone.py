import os
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec

# .env dosyasını yükle
load_dotenv()

# 1. Pinecone istemcisi oluştur
api_key = os.getenv("PINECONE_API_KEY")
if not api_key:
    raise ValueError("PINECONE_API_KEY bulunamadı! Lütfen .env dosyasını kontrol edin.")

pc = Pinecone(api_key=api_key)

# 2. Index adı
index_name = os.getenv("PINECONE_INDEX_NAME", "movies")

# 3. Index oluştur (yoksa)
if index_name not in pc.list_indexes().names():
    pc.create_index(
        name=index_name,
        dimension=384,
        metric="cosine",
        spec=ServerlessSpec(
            cloud="aws",          # genelde bu olur
            region="us-east-1"    # senin environment'ın
        )
    )

# 4. Index'e bağlan
index = pc.Index(index_name)

# 5. Verileri oku
embeddings = np.load("embeddings/movie_vectors.npy")
df = pd.read_csv("embeddings/movie_metadata.csv")

# 6. Vektörleri hazırla
vectors = [
    {
        "id": str(i),
        "values": embeddings[i].tolist(),
        "metadata": {"title": df['title'][i]}
    }
    for i in range(len(df))
]

# 7. Yükleme işlemi (100'erli parçalarla)
for i in range(0, len(vectors), 100):
    index.upsert(vectors=vectors[i:i+100])

print("✅ Vektörler Pinecone'a başarıyla yüklendi.")
