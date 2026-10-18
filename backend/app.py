import os
import re
import json
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import requests
import pandas as pd
from dotenv import load_dotenv
from pinecone import Pinecone
from sentence_transformers import SentenceTransformer

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("smartmovierec")

# Load environment variables
load_dotenv()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
PINECONE_INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "movies")
OMDB_API_KEY = os.getenv("OMDB_API_KEY", "trilogy")

if not PINECONE_API_KEY:
    raise ValueError("PINECONE_API_KEY is missing! Check your .env configuration.")

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "movies.csv"
CACHE_PATH = BASE_DIR / "embeddings" / "movie_cache.json"

# --- 1. Load ML Model & Vector DB ---
logger.info("Loading SentenceTransformer model 'all-MiniLM-L6-v2'...")
model = SentenceTransformer("all-MiniLM-L6-v2")

logger.info(f"Connecting to Pinecone index '{PINECONE_INDEX_NAME}'...")
pc = Pinecone(api_key=PINECONE_API_KEY)
index = pc.Index(PINECONE_INDEX_NAME)

# --- 2. Load Local Movie Dataset for Fast Metadata Lookup ---
MOVIE_METADATA: Dict[str, Dict[str, Any]] = {}
ALL_GENRES: List[str] = []

def parse_title_and_year(raw_title: str):
    """
    Extracts year and formats titles like 'American President, The (1995)' to 'The American President'.
    """
    year_match = re.search(r"\((\d{4})\)", raw_title)
    year = year_match.group(1) if year_match else None
    
    clean = re.sub(r"\s*\(\d{4}\)", "", raw_title).strip()
    match_article = re.match(r"^(.*),\s*(The|A|An)$", clean, re.IGNORECASE)
    if match_article:
        clean = f"{match_article.group(2)} {match_article.group(1)}"
    return clean, year

if DATA_PATH.exists():
    logger.info(f"Loading local dataset from {DATA_PATH}...")
    df = pd.read_csv(DATA_PATH)
    genres_set = set()
    for _, row in df.iterrows():
        raw_t = str(row["title"])
        clean_t, yr = parse_title_and_year(raw_t)
        raw_genres = str(row["genres"]).split("|") if pd.notna(row["genres"]) else []
        filtered_genres = [g.strip() for g in raw_genres if g.strip() and g.strip() != "(no genres listed)"]
        for g in filtered_genres:
            genres_set.add(g)
        
        MOVIE_METADATA[raw_t] = {
            "clean_title": clean_t,
            "year": yr,
            "genres": filtered_genres
        }
    ALL_GENRES = sorted(list(genres_set))
    logger.info(f"Loaded {len(MOVIE_METADATA)} movies and {len(ALL_GENRES)} unique genres.")

# --- 3. Movie Details Cache & Enrichment ---
MOVIE_DETAILS_CACHE: Dict[str, Dict[str, Any]] = {}

# Load persistent cache if exists
if CACHE_PATH.exists():
    try:
        with open(CACHE_PATH, "r", encoding="utf-8") as f:
            MOVIE_DETAILS_CACHE = json.load(f)
            logger.info(f"Loaded {len(MOVIE_DETAILS_CACHE)} cached movie details from disk.")
    except Exception as e:
        logger.warning(f"Could not load movie cache: {e}")

def save_cache_to_disk():
    try:
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(MOVIE_DETAILS_CACHE, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.warning(f"Could not save movie cache: {e}")

def fetch_movie_enrichment(raw_title: str) -> Dict[str, Any]:
    """
    Fetches poster, ratings, director, actors, and plot synopsis from OMDb API.
    Uses in-memory & disk cache for fast response times.
    """
    if raw_title in MOVIE_DETAILS_CACHE:
        return MOVIE_DETAILS_CACHE[raw_title]

    meta = MOVIE_METADATA.get(raw_title, {})
    clean_title, year = parse_title_and_year(raw_title)

    details = {
        "title": clean_title,
        "year": year or meta.get("year"),
        "genres": meta.get("genres", []),
        "poster": None,
        "plot": None,
        "imdb_rating": None,
        "runtime": None,
        "director": None,
        "actors": None,
        "imdb_url": None
    }

    if OMDB_API_KEY:
        try:
            params = {"t": clean_title, "apikey": OMDB_API_KEY}
            if year:
                params["y"] = year
            resp = requests.get("http://www.omdbapi.com/", params=params, timeout=2.5)
            if resp.status_code == 200:
                data = resp.json()
                if data.get("Response") == "True":
                    poster = data.get("Poster")
                    details["poster"] = poster if poster and poster != "N/A" else None
                    details["plot"] = data.get("Plot") if data.get("Plot") != "N/A" else None
                    details["imdb_rating"] = data.get("imdbRating") if data.get("imdbRating") != "N/A" else None
                    details["runtime"] = data.get("Runtime") if data.get("Runtime") != "N/A" else None
                    details["director"] = data.get("Director") if data.get("Director") != "N/A" else None
                    details["actors"] = data.get("Actors") if data.get("Actors") != "N/A" else None
                    imdb_id = data.get("imdbID")
                    if imdb_id and imdb_id != "N/A":
                        details["imdb_url"] = f"https://www.imdb.com/title/{imdb_id}"
        except Exception as err:
            logger.debug(f"OMDb lookup error for '{clean_title}': {err}")

    MOVIE_DETAILS_CACHE[raw_title] = details
    if len(MOVIE_DETAILS_CACHE) % 10 == 0:
        save_cache_to_disk()

    return details


# --- 4. FastAPI Application ---
app = FastAPI(
    title="🎬 Smart Movie Recommender API",
    description="Vector-powered semantic movie recommendation engine using Pinecone & SentenceTransformers.",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- 5. Request & Response Schemas ---
class QueryRequest(BaseModel):
    query: str = Field(..., description="Natural language description or mood of the movie to find", min_length=1)
    top_k: int = Field(12, ge=1, le=100, description="Number of movie recommendations to return")
    genre_filter: Optional[str] = Field(None, description="Optional genre to filter by (e.g. 'Sci-Fi', 'Comedy')")

class MovieItem(BaseModel):
    raw_title: str
    title: str
    year: Optional[str]
    genres: List[str]
    similarity_score: float
    match_percentage: int
    poster: Optional[str]
    plot: Optional[str]
    imdb_rating: Optional[str]
    runtime: Optional[str]
    director: Optional[str]
    actors: Optional[str]
    imdb_url: Optional[str]

class RecommendResponse(BaseModel):
    query: str
    genre_filter: Optional[str]
    total_found: int
    recommendations: List[MovieItem]


# --- 6. Endpoints ---
@app.get("/health")
@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "service": "Smart Movie Recommender API",
        "version": "2.0.0",
        "index": PINECONE_INDEX_NAME,
        "cached_movies": len(MOVIE_DETAILS_CACHE),
        "total_catalog_movies": len(MOVIE_METADATA)
    }

@app.get("/genres")
@app.get("/api/genres")
def get_genres():
    """Returns available genres for user filtering."""
    return {"genres": ["All"] + ALL_GENRES}

@app.post("/recommend", response_model=RecommendResponse)
@app.post("/api/recommend", response_model=RecommendResponse)
def recommend(request: QueryRequest):
    """
    Computes vector embedding for the query and retrieves semantic nearest neighbors from Pinecone.
    """
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    try:
        # Encode query
        query_vector = model.encode(request.query).tolist()

        # If genre filter requested, query more candidates to filter locally
        search_k = request.top_k * 4 if request.genre_filter and request.genre_filter.lower() != "all" else request.top_k
        results = index.query(vector=query_vector, top_k=search_k, include_metadata=True)

        recommendations: List[MovieItem] = []
        for match in results.get("matches", []):
            raw_title = match["metadata"].get("title", "")
            meta = MOVIE_METADATA.get(raw_title, {})
            movie_genres = meta.get("genres", [])

            # Apply genre filter if provided
            if request.genre_filter and request.genre_filter.lower() != "all":
                if request.genre_filter.lower() not in [g.lower() for g in movie_genres]:
                    continue

            score = float(match.get("score", 0.0))
            # Pinecone cosine score is roughly 0.0 to 1.0 (or -1.0 to 1.0)
            # Map cosine similarity to an intuitive 0-100% score
            match_percentage = max(0, min(100, int(score * 100)))

            # Fetch enriched poster & plot
            enrichment = fetch_movie_enrichment(raw_title)

            item = MovieItem(
                raw_title=raw_title,
                title=enrichment["title"],
                year=enrichment["year"],
                genres=movie_genres or enrichment["genres"],
                similarity_score=round(score, 4),
                match_percentage=match_percentage,
                poster=enrichment.get("poster"),
                plot=enrichment.get("plot"),
                imdb_rating=enrichment.get("imdb_rating"),
                runtime=enrichment.get("runtime"),
                director=enrichment.get("director"),
                actors=enrichment.get("actors"),
                imdb_url=enrichment.get("imdb_url")
            )
            recommendations.append(item)

            if len(recommendations) >= request.top_k:
                break

        return RecommendResponse(
            query=request.query,
            genre_filter=request.genre_filter if request.genre_filter != "All" else None,
            total_found=len(recommendations),
            recommendations=recommendations
        )

    except Exception as e:
        logger.error(f"Error processing recommendation: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Recommendation failed: {str(e)}")


# --- 7. Serve Static Frontend (React Production Build) ---
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
if FRONTEND_DIST.exists():
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")

