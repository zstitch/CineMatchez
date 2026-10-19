# 🎬 CineMatchez — Smart Movie Recommender

> An AI-powered, vector-based semantic movie recommendation system that finds movies based on natural language descriptions, moods, and concepts rather than simple keyword matches.

---

## ✨ Features

- **🧠 Semantic Vector Search**: Uses the HuggingFace `sentence-transformers/all-MiniLM-L6-v2` model to encode user queries into 384-dimensional dense vectors.
- **⚡ Pinecone Cloud Vector DB**: Real-time cosine similarity search over thousands of movie vector embeddings stored in a serverless index.
- **🔥 Live Trending & Most Watched Charts**: Real-time weekly and monthly global streaming & box office charts with instant 1-click semantic vector matching.
- **🖼️ Rich Movie Artwork & Metadata**: Fetches high-resolution movie posters, IMDb ratings, runtime, directors, actors, and plot synopses via the OMDb API with persistent caching.
- **🎭 Genre Filtering & Match Scores**: Filter recommendations by specific genres (Sci-Fi, Action, Comedy, Drama, etc.) and view match percentages (e.g., `92% Match`).
- **🎨 Ultra-Premium React Cinematic UI**: Built with React (Vite) featuring strict 2:3 aspect ratio movie posters, backdrop blur modal dialogues, watchlist persistence, and smooth GPU-accelerated micro-animations.
- **🔒 Secure Credentials**: Environment-variable-based configuration (`.env`) preventing key leakage.
- **🚀 Single-Command Launcher**: Launch both FastAPI backend and React frontend with `python run_app.py`.

---

## 🏗️ Architecture

```mermaid
flowchart TD
    User([User]) -->|Natural Language Query| UI[Modern React App :5173 / :8000]
    UI -->|POST /recommend| API[FastAPI Backend :8000]
    API -->|Generate 384-d Embedding| Transformer[all-MiniLM-L6-v2 Model]
    API -->|Vector Nearest Neighbor Search| Pinecone[(Pinecone Vector DB)]
    Pinecone -->|Top K Movie Matches & Scores| API
    API -->|Fetch Poster & Synopsis| OMDb[(OMDb Metadata Cache)]
    API -->|Enriched JSON Response| UI
    UI -->|Visual Movie Cards & Detail Modals| User
```

---

## 📂 Project Structure

```
smartmovierec/
├── backend/
│   ├── app.py                # FastAPI server with /recommend, /genres, /health
│   └── streamlit_app.py      # Optional legacy Streamlit UI
├── frontend/                 # Modern React UI (Vite + Vanilla CSS Design System)
│   ├── src/
│   │   ├── App.jsx           # Main React component (Grid, Modals, Watchlist)
│   │   ├── App.css           # Cinematic layout and card styling
│   │   └── index.css         # Design system tokens, variables, animations
│   ├── dist/                 # Production build (served directly by FastAPI)
│   └── package.json
├── data/
│   └── movies.csv            # MovieLens dataset (movieId, title, genres)
├── embeddings/
│   ├── movie_vectors.npy     # Precomputed 384-d vector embeddings
│   ├── movie_metadata.csv    # Extracted movie metadata
│   └── movie_cache.json      # Persistent cache for posters & synopses
├── run_app.py                # Launcher for FastAPI & React dev server
├── requirements.txt          # Python dependencies
├── .env                      # Environment secrets (API keys)
└── README.md                 # Project documentation
```

---

## 🚀 Quick Start

### 1. Prerequisites
- Python 3.10+
- Node.js 18+ (tested with v24)
- Pinecone API key

### 2. Installation
```bash
# Clone the repository
git clone https://github.com/ZeynepxSude/CineMatchez.git
cd CineMatchez

# Install Python backend dependencies
pip install -r requirements.txt

# Install React frontend dependencies
cd frontend
npm install
cd ..
```

### 3. Environment Configuration
Copy `.env.example` to `.env` and fill in your credentials:
```bash
# On Linux/macOS
cp .env.example .env

# On Windows (PowerShell)
Copy-Item .env.example .env
```

Edit `.env` with your API keys:
```env
PINECONE_API_KEY=your_pinecone_api_key_here
PINECONE_INDEX_NAME=movies
OMDB_API_KEY=your_omdb_key_or_trilogy
```

### 4. Running the App
Run both FastAPI backend and modern React frontend with a single command:
```bash
python run_app.py
```

- **Modern React Web UI:** [http://localhost:5173](http://localhost:5173) (Dev Server with Hot-Reload)
- **FastAPI / Built Frontend:** [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **Interactive Swagger Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)


---

## 📡 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Health check & system diagnostics |
| `GET` | `/genres` | List of available genres for filtering |
| `GET` | `/trending` | Live global most watched & trending movies (weekly & monthly) |
| `POST` | `/recommend` | Semantic vector search endpoint |

#### Example `/recommend` Request:
```json
{
  "query": "astronaut stranded in space trying to survive",
  "top_k": 5,
  "genre_filter": "Sci-Fi"
}
```
