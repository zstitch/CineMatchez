import pandas as pd
import numpy as np
from sentence_transformers import SentenceTransformer

# 1. Modeli yükle
model = SentenceTransformer('all-MiniLM-L6-v2')

# 2. Filmleri oku
df = pd.read_csv("data/movies.csv")

# 3. Başlık ve türleri birleştir
df['text'] = df['title'] + " " + df['genres']

# 4. Metinleri vektörlere çevir
embeddings = model.encode(df['text'].tolist(), show_progress_bar=True)

# 5. Vektörleri ve açıklamaları kaydet
np.save("embeddings/movie_vectors.npy", embeddings)
df.to_csv("embeddings/movie_metadata.csv", index=False)

print("✅ Embedding işlemi tamamlandı.")
