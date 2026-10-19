import os
import re
import time
import json
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any
from concurrent.futures import ThreadPoolExecutor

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
pc = None
index = None
try:
    pc = Pinecone(api_key=PINECONE_API_KEY)
    index = pc.Index(PINECONE_INDEX_NAME)
    logger.info(f"Connected to Pinecone index '{PINECONE_INDEX_NAME}'.")
except Exception as e:
    logger.warning(f"Could not connect to Pinecone index on startup: {e}. Will reconnect on demand.")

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


# --- 3b. Trending / Most Watched Movies Cache & Retrieval ---
TRENDING_CACHE_PATH = BASE_DIR / "embeddings" / "trending_cache.json"
TRENDING_CACHE: Dict[str, Any] = {}
TRENDING_CACHE_TTL = 3600 * 6  # 6 hours cache

if TRENDING_CACHE_PATH.exists():
    try:
        with open(TRENDING_CACHE_PATH, "r", encoding="utf-8") as f:
            TRENDING_CACHE = json.load(f)
            logger.info(f"Loaded trending movies cache from disk ({len(TRENDING_CACHE)} windows).")
    except Exception as e:
        logger.warning(f"Could not load trending cache: {e}")

def save_trending_cache_to_disk():
    try:
        TRENDING_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(TRENDING_CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(TRENDING_CACHE, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.warning(f"Could not save trending cache: {e}")

OFFLINE_TRENDING_FALLBACK = [
    {
        "title": "Dune: Part Two",
        "year": "2024",
        "genres": ["Action", "Adventure", "Sci-Fi"],
        "poster": "https://m.media-amazon.com/images/M/MV5BN2QyZGU4ZDctOWMzMy00NTc5LThlOGQtODhmNDI1NmY5YzAwXkEyXkFqcGc@._V1_SX300.jpg",
        "plot": "Paul Atreides unites with Chani and the Fremen while seeking revenge against the conspirators who destroyed his family.",
        "director": "Denis Villeneuve",
        "imdb_rating": "8.5",
        "runtime": "166 min"
    },
    {
        "title": "Oppenheimer",
        "year": "2023",
        "genres": ["Biography", "Drama", "History"],
        "poster": "https://m.media-amazon.com/images/M/MV5BMDBmYTZjNjUtN2M1MS00MTQ2LTk2ODgtNzc2M2QyZGE5NTVjXkEyXkFqcGc@._V1_SX300.jpg",
        "plot": "The story of American scientist J. Robert Oppenheimer and his role in the development of the atomic bomb.",
        "director": "Christopher Nolan",
        "imdb_rating": "8.9",
        "runtime": "180 min"
    },
    {
        "title": "Spider-Man: Across the Spider-Verse",
        "year": "2023",
        "genres": ["Animation", "Action", "Adventure"],
        "poster": "https://m.media-amazon.com/images/M/MV5BNThiZjA3MjItZGY5Ni00ZmJhLWEwN2EtOTBlYTA4Y2E0M2ZmXkEyXkFqcGc@._V1_SX300.jpg",
        "plot": "Miles Morales catapults across the Multiverse, where he encounters a team of Spider-People charged with protecting its very existence.",
        "director": "Joaquim Dos Santos, Kemp Powers",
        "imdb_rating": "8.6",
        "runtime": "140 min"
    },
    {
        "title": "The Dark Knight",
        "year": "2008",
        "genres": ["Action", "Crime", "Drama"],
        "poster": "https://m.media-amazon.com/images/M/MV5BMTMxNTMwODM0NF5BMl5BanBnXkFtZTcwODAyMTk2Mw@@._V1_SX300.jpg",
        "plot": "When the menace known as the Joker wreaks havoc and chaos on the people of Gotham, Batman must fight injustice.",
        "director": "Christopher Nolan",
        "imdb_rating": "9.0",
        "runtime": "152 min"
    },
    {
        "title": "Interstellar",
        "year": "2014",
        "genres": ["Adventure", "Drama", "Sci-Fi"],
        "poster": "https://m.media-amazon.com/images/M/MV5BYzdjMDAxZGItMjI2My00ODA1LTlkNzItOWFjMDU5ZDJlYWY3XkEyXkFqcGc@._V1_SX300.jpg",
        "plot": "A team of explorers travel through a wormhole in space in an attempt to ensure humanity's survival.",
        "director": "Christopher Nolan",
        "imdb_rating": "8.7",
        "runtime": "169 min"
    },
    {
        "title": "Inception",
        "year": "2010",
        "genres": ["Action", "Adventure", "Sci-Fi"],
        "poster": "https://m.media-amazon.com/images/M/MV5BMjAxMzY3NjcxNF5BMl5BanBnXkFtZTcwNTI5OTM0Mw@@._V1_SX300.jpg",
        "plot": "A thief who steals corporate secrets through dream-sharing technology is given the inverse task of planting an idea.",
        "director": "Christopher Nolan",
        "imdb_rating": "8.8",
        "runtime": "148 min"
    }
]

def get_offline_fallback_trending() -> List[Dict[str, Any]]:
    res = []
    for idx, item in enumerate(OFFLINE_TRENDING_FALLBACK, 1):
        raw_t = f"{item['title']} ({item['year']})"
        res.append({
            "raw_title": raw_t,
            "title": item["title"],
            "year": item["year"],
            "genres": item["genres"],
            "similarity_score": round(1.0 - (idx * 0.015), 3),
            "match_percentage": max(70, 100 - (idx * 2)),
            "poster": item["poster"],
            "plot": item["plot"],
            "imdb_rating": item["imdb_rating"],
            "runtime": item["runtime"],
            "director": item["director"],
            "actors": None,
            "imdb_url": None,
            "rank": idx,
            "trend_badge": f"#{idx} Most Watched"
        })
    return res

def fetch_trending_movies(time_window: str = "week", limit: int = 36) -> Dict[str, Any]:
    current_time = time.time()
    cached = TRENDING_CACHE.get(time_window)
    if cached and (current_time - cached.get("timestamp", 0) < TRENDING_CACHE_TTL) and len(cached.get("movies", [])) >= limit:
        logger.info(f"Returning cached trending movies for '{time_window}'.")
        return cached

    tmdb_key = os.getenv("TMDB_API_KEY")
    movies: List[Dict[str, Any]] = []
    source = "Apple Global Charts"

    if tmdb_key:
        try:
            endpoint = (
                f"https://api.themoviedb.org/3/trending/movie/{'week' if time_window == 'week' else 'day'}?api_key={tmdb_key}"
                if time_window == "week"
                else f"https://api.themoviedb.org/3/movie/popular?api_key={tmdb_key}&page=1"
            )
            r = requests.get(endpoint, timeout=5)
            if r.status_code == 200:
                results = r.json().get("results", [])
                source = "TMDB Trending"
                for idx, item in enumerate(results[:limit], 1):
                    title = item.get("title") or item.get("original_title", "Unknown")
                    rel_date = item.get("release_date", "")
                    year = rel_date[:4] if rel_date else None
                    poster_path = item.get("poster_path")
                    poster_url = f"https://image.tmdb.org/t/p/w780{poster_path}" if poster_path else None
                    vote_avg = item.get("vote_average")
                    imdb_rating = str(round(vote_avg, 1)) if vote_avg else None
                    badge = f"#{idx} Trending"
                    
                    movies.append({
                        "raw_title": f"{title} ({year})" if year else title,
                        "title": title,
                        "year": year,
                        "genres": ["Trending"],
                        "similarity_score": round(1.0 - (idx * 0.015), 3),
                        "match_percentage": max(60, 100 - (idx * 2)),
                        "poster": poster_url,
                        "plot": item.get("overview"),
                        "imdb_rating": imdb_rating,
                        "runtime": None,
                        "director": None,
                        "actors": None,
                        "imdb_url": None,
                        "rank": idx,
                        "trend_badge": badge
                    })
        except Exception as e:
            logger.warning(f"TMDB trending fetch failed: {e}")

    # Fallback / Primary Default: Apple iTunes Global Top Movies Chart
    if not movies:
        try:
            feed_url = f"https://itunes.apple.com/us/rss/topmovies/limit={limit}/json"
            r = requests.get(feed_url, timeout=6)
            if r.status_code == 200:
                entries = r.json().get("feed", {}).get("entry", [])
                temp_movies = []
                for idx, e in enumerate(entries, 1):
                    name = e.get("im:name", {}).get("label", "")
                    summary = e.get("summary", {}).get("label", "")
                    genre = e.get("category", {}).get("attributes", {}).get("term", "")
                    raw_date = e.get("im:releaseDate", {}).get("label", "")
                    year = raw_date[:4] if raw_date else "2026"
                    director = e.get("im:artist", {}).get("label", "")
                    images = e.get("im:image", [])
                    poster = images[-1].get("label") if images else None
                    if poster:
                        poster = re.sub(r"/\d+x\d+bb\.", "/600x900bb.", poster)
                    badge = f"#{idx} Most Watched"
                    raw_title = f"{name} ({year})" if year else name

                    temp_movies.append({
                        "raw_title": raw_title,
                        "title": name,
                        "year": year,
                        "genres": [genre] if genre else ["Drama"],
                        "similarity_score": round(1.0 - (idx * 0.012), 3),
                        "match_percentage": max(65, 100 - idx),
                        "poster": poster,
                        "plot": summary,
                        "director": director,
                        "imdb_rating": None,
                        "runtime": None,
                        "actors": None,
                        "imdb_url": None,
                        "rank": idx,
                        "trend_badge": badge
                    })

                # Concurrently enrich top entries with OMDb for IMDb ratings & runtime
                def enrich_meta(m):
                    clean_t = m["title"]
                    yr = m.get("year")
                    if OMDB_API_KEY:
                        try:
                            params = {"t": clean_t, "apikey": OMDB_API_KEY}
                            if yr:
                                params["y"] = yr
                            resp = requests.get("http://www.omdbapi.com/", params=params, timeout=1.8)
                            if resp.status_code == 200:
                                d = resp.json()
                                if d.get("Response") == "True":
                                    if d.get("imdbRating") and d.get("imdbRating") != "N/A":
                                        m["imdb_rating"] = d.get("imdbRating")
                                    if d.get("Runtime") and d.get("Runtime") != "N/A":
                                        m["runtime"] = d.get("Runtime")
                                    if d.get("Actors") and d.get("Actors") != "N/A":
                                        m["actors"] = d.get("Actors")
                                    if d.get("Director") and d.get("Director") != "N/A" and not m.get("director"):
                                        m["director"] = d.get("Director")
                                    if d.get("imdbID") and d.get("imdbID") != "N/A":
                                        m["imdb_url"] = f"https://www.imdb.com/title/{d.get('imdbID')}"
                        except Exception:
                            pass
                    return m

                with ThreadPoolExecutor(max_workers=6) as executor:
                    movies = list(executor.map(enrich_meta, temp_movies))
                source = "Apple iTunes Global Charts"
        except Exception as e:
            logger.error(f"Error fetching Apple top movies: {e}")

    # Fallback to curated popular list if network failed completely
    if not movies:
        source = "Curated Popular Archive"
        movies = get_offline_fallback_trending()

    payload = {
        "timestamp": current_time,
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
        "source": source,
        "time_window": time_window,
        "total_found": len(movies),
        "movies": movies
    }
    TRENDING_CACHE[time_window] = payload
    save_trending_cache_to_disk()
    return payload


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
    year: Optional[str] = None
    genres: List[str] = []
    similarity_score: Optional[float] = 0.0
    match_percentage: Optional[int] = 0
    poster: Optional[str] = None
    plot: Optional[str] = None
    imdb_rating: Optional[str] = None
    runtime: Optional[str] = None
    director: Optional[str] = None
    actors: Optional[str] = None
    imdb_url: Optional[str] = None
    rank: Optional[int] = None
    trend_badge: Optional[str] = None

class RecommendResponse(BaseModel):
    query: str
    genre_filter: Optional[str]
    total_found: int
    recommendations: List[MovieItem]

class TrendingResponse(BaseModel):
    time_window: str
    total_found: int
    updated_at: str
    source: str
    movies: List[MovieItem]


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
        "total_catalog_movies": len(MOVIE_METADATA),
        "trending_cached_windows": list(TRENDING_CACHE.keys())
    }

@app.get("/trending", response_model=TrendingResponse)
@app.get("/api/trending", response_model=TrendingResponse)
def get_trending(
    time_window: str = Query("week", pattern="^(week|month)$"),
    limit: int = Query(24, ge=1, le=50)
):
    """
    Returns the most watched / trending movies globally.
    Updated continuously and cached for instant response.
    """
    data = fetch_trending_movies(time_window=time_window, limit=limit)
    return TrendingResponse(
        time_window=data.get("time_window", time_window),
        total_found=data.get("total_found", len(data.get("movies", []))),
        updated_at=data.get("updated_at", ""),
        source=data.get("source", "Live Charts"),
        movies=data.get("movies", [])[:limit]
    )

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
        global index, pc
        if index is None:
            pc = Pinecone(api_key=PINECONE_API_KEY)
            index = pc.Index(PINECONE_INDEX_NAME)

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

