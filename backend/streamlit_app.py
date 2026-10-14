import os
import streamlit as st
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

BACKEND_HOST = os.getenv("BACKEND_HOST", "127.0.0.1")
BACKEND_PORT = os.getenv("BACKEND_PORT", "8000")
BACKEND_URL = f"http://{BACKEND_HOST}:{BACKEND_PORT}"

# Page configuration
st.set_page_config(
    page_title="CineMatchez — Smart Movie Recommender",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for modern dark-mode cinematic styling
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', sans-serif;
    }

    /* Main Container Padding */
    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 1300px;
    }

    /* Hero Banner Header */
    .hero-container {
        background: linear-gradient(135deg, rgba(30, 41, 59, 0.7) 0%, rgba(15, 23, 42, 0.9) 100%);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 16px;
        padding: 2.5rem 2rem;
        margin-bottom: 2rem;
        text-align: center;
        box-shadow: 0 10px 30px rgba(0, 0, 0, 0.3);
        backdrop-filter: blur(10px);
    }

    .hero-badge {
        display: inline-block;
        background: linear-gradient(90deg, #6366f1, #8b5cf6);
        color: white;
        padding: 0.35rem 0.9rem;
        border-radius: 20px;
        font-size: 0.85rem;
        font-weight: 700;
        letter-spacing: 0.05em;
        text-transform: uppercase;
        margin-bottom: 0.8rem;
    }

    .hero-title {
        font-size: 2.8rem;
        font-weight: 800;
        background: linear-gradient(135deg, #ffffff 0%, #cbd5e1 50%, #94a3b8 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0;
        line-height: 1.2;
    }

    .hero-subtitle {
        color: #94a3b8;
        font-size: 1.15rem;
        max-width: 680px;
        margin: 0.8rem auto 0;
        line-height: 1.5;
    }

    /* Movie Cards */
    .movie-card {
        background: rgba(30, 41, 59, 0.5);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 14px;
        overflow: hidden;
        transition: transform 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease;
        margin-bottom: 1.5rem;
        height: 100%;
        display: flex;
        flex-direction: column;
        box-shadow: 0 4px 15px rgba(0, 0, 0, 0.2);
    }

    .movie-card:hover {
        transform: translateY(-4px);
        border-color: rgba(99, 102, 241, 0.4);
        box-shadow: 0 12px 28px rgba(99, 102, 241, 0.15);
    }

    .poster-wrap {
        position: relative;
        width: 100%;
        height: 380px;
        overflow: hidden;
        background-color: #0f172a;
    }

    .poster-img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        transition: transform 0.3s ease;
    }

    .movie-card:hover .poster-img {
        transform: scale(1.03);
    }

    .poster-fallback {
        width: 100%;
        height: 100%;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        background: linear-gradient(135deg, #1e293b, #0f172a);
        color: #64748b;
        font-size: 3rem;
    }

    .card-content {
        padding: 1.25rem;
        display: flex;
        flex-direction: column;
        flex-grow: 1;
    }

    .card-title {
        font-size: 1.25rem;
        font-weight: 700;
        color: #f8fafc;
        margin: 0 0 0.4rem 0;
        line-height: 1.3;
    }

    .meta-badges {
        display: flex;
        flex-wrap: wrap;
        gap: 0.4rem;
        margin-bottom: 0.75rem;
        align-items: center;
    }

    .score-badge {
        background: rgba(16, 185, 129, 0.15);
        color: #34d399;
        border: 1px solid rgba(16, 185, 129, 0.3);
        padding: 0.2rem 0.55rem;
        border-radius: 6px;
        font-size: 0.8rem;
        font-weight: 700;
    }

    .year-badge {
        background: rgba(255, 255, 255, 0.08);
        color: #cbd5e1;
        padding: 0.2rem 0.55rem;
        border-radius: 6px;
        font-size: 0.8rem;
        font-weight: 600;
    }

    .rating-badge {
        background: rgba(245, 158, 11, 0.15);
        color: #fbbf24;
        border: 1px solid rgba(245, 158, 11, 0.3);
        padding: 0.2rem 0.55rem;
        border-radius: 6px;
        font-size: 0.8rem;
        font-weight: 700;
    }

    .genre-tag {
        display: inline-block;
        background: rgba(99, 102, 241, 0.12);
        color: #a5b4fc;
        padding: 0.15rem 0.5rem;
        border-radius: 4px;
        font-size: 0.72rem;
        font-weight: 600;
        margin-right: 0.25rem;
        margin-bottom: 0.25rem;
    }

    .plot-text {
        color: #94a3b8;
        font-size: 0.88rem;
        line-height: 1.5;
        margin-top: 0.6rem;
        flex-grow: 1;
    }

    .imdb-btn {
        display: inline-block;
        background: #f59e0b;
        color: #000 !important;
        font-weight: 700;
        padding: 0.45rem 0.9rem;
        border-radius: 6px;
        text-decoration: none !important;
        font-size: 0.82rem;
        text-align: center;
        margin-top: 0.8rem;
    }

    /* Suggestion Chips */
    .chip-btn {
        margin-right: 0.5rem;
        margin-bottom: 0.5rem;
    }
</style>
""", unsafe_allow_html=True)


# --- Helper Functions ---
@st.cache_data(ttl=600)
def check_backend_health():
    try:
        res = requests.get(f"{BACKEND_URL}/health", timeout=3)
        if res.status_code == 200:
            return True, res.json()
    except Exception:
        pass
    return False, {}

@st.cache_data(ttl=3600)
def fetch_genres():
    try:
        res = requests.get(f"{BACKEND_URL}/genres", timeout=3)
        if res.status_code == 200:
            return res.json().get("genres", ["All"])
    except Exception:
        pass
    return ["All"]

def get_recommendations(query: str, top_k: int, genre_filter: str):
    payload = {
        "query": query,
        "top_k": top_k,
        "genre_filter": None if genre_filter == "All" else genre_filter
    }
    res = requests.post(f"{BACKEND_URL}/recommend", json=payload, timeout=20)
    if res.status_code == 200:
        return res.json()
    else:
        raise Exception(f"API Error ({res.status_code}): {res.text}")


# --- Sidebar Setup ---
with st.sidebar:
    st.markdown("### ⚙️ Engine Settings")
    
    # Check Backend Status
    is_live, health_data = check_backend_health()
    if is_live:
        st.success("🟢 **Pinecone & API Live**")
        with st.expander("📊 System Diagnostics", expanded=False):
            st.write(f"**Index:** `{health_data.get('index', 'movies')}`")
            st.write(f"**Movies in Catalog:** `{health_data.get('total_catalog_movies', '9,742')}`")
            st.write(f"**Cached Details:** `{health_data.get('cached_movies', 0)}`")
            st.write(f"**Model:** `all-MiniLM-L6-v2` (384-d)")
    else:
        st.error(f"🔴 **Backend Offline** ({BACKEND_URL})")
        st.info("Start the FastAPI server via:\n`python -m uvicorn backend.app:app`")

    st.markdown("---")
    
    # Controls
    top_k = st.slider("🔢 Number of Recommendations", min_value=3, max_value=15, value=6, step=1)
    
    available_genres = fetch_genres()
    selected_genre = st.selectbox("🎭 Filter by Genre", options=available_genres, index=0)

    st.markdown("---")
    st.markdown("### 💡 Search Tips")
    st.markdown("""
    * Describe **themes**, **moods**, or **plot elements**:
      * *"gritty detective uncovering conspiracy"*
      * *"wholesome cozy animation with magical creatures"*
      * *"isolated spaceship psychological horror"*
    * You can also paste film synopses or concepts!
    """)


# --- Main Header ---
st.markdown("""
<div class="hero-container">
    <div class="hero-badge">AI Semantic Recommendation Engine</div>
    <h1 class="hero-title">🎬 CineMatchez</h1>
    <p class="hero-subtitle">
        Type what kind of movie you're in the mood for in plain English. Our 384-dimensional vector embedding model will discover the perfect film for your night.
    </p>
</div>
""", unsafe_allow_html=True)


# --- Quick Prompt Chips ---
st.markdown("##### ⚡ Quick Inspiration Prompts:")
col_chips = st.columns(4)

chip_prompts = [
    ("🌌 Space & Wormholes", "interstellar space exploration and wormholes"),
    ("🕵️ Gritty Crime Noir", "dark gritty crime detective murder mystery"),
    ("😂 Nostalgic 90s Comedy", "funny hilarious lighthearted family comedy"),
    ("🤖 Cyberpunk AI Future", "cyberpunk futuristic robots and artificial intelligence")
]

# Track query in session state
if "search_query" not in st.session_state:
    st.session_state.search_query = ""

for i, (label, prompt_text) in enumerate(chip_prompts):
    if col_chips[i].button(label, key=f"chip_{i}", use_container_width=True):
        st.session_state.search_query = prompt_text
        st.rerun()


# --- Search Bar & Action ---
st.markdown("---")

search_col, btn_col = st.columns([5, 1])

with search_col:
    query_input = st.text_input(
        "Describe your ideal movie:",
        value=st.session_state.search_query,
        placeholder="e.g., A suspenseful thriller about parallel universes or time loops...",
        label_visibility="collapsed"
    )

with btn_col:
    search_clicked = st.button("🔍 Recommend", type="primary", use_container_width=True)


# --- Execution & Results Rendering ---
active_query = query_input.strip()

if (search_clicked or active_query) and active_query:
    with st.spinner("🧠 Computing semantic embeddings & querying Pinecone vector index..."):
        try:
            results = get_recommendations(active_query, top_k, selected_genre)
            recs = results.get("recommendations", [])
            total = results.get("total_found", len(recs))

            st.markdown(f"### 🎯 Found **{total}** Top Recommendations for *\"{active_query}\"*")
            if selected_genre and selected_genre != "All":
                st.caption(f"Filtered by genre: **{selected_genre}**")

            if not recs:
                st.warning("No movies matched your query with the selected filters. Try broadening your description or selecting 'All' genres.")
            else:
                # Render in a clean 3-column responsive grid
                cols = st.columns(3)
                for idx, movie in enumerate(recs):
                    col = cols[idx % 3]
                    with col:
                        # Card HTML
                        poster_url = movie.get("poster")
                        if poster_url:
                            poster_html = f'<img src="{poster_url}" class="poster-img" alt="{movie["title"]}">'
                        else:
                            poster_html = '<div class="poster-fallback">🎬<div style="font-size:0.9rem; margin-top:8px;">No Poster Available</div></div>'

                        genres_html = "".join([f'<span class="genre-tag">{g}</span>' for g in movie.get("genres", [])[:4]])
                        
                        rating_val = movie.get("imdb_rating")
                        rating_html = f'<span class="rating-badge">⭐ {rating_val}/10</span>' if rating_val else ''
                        year_val = movie.get("year") or "N/A"
                        score_val = movie.get("match_percentage", 0)

                        plot_snippet = movie.get("plot") or "No synopsis available for this title."
                        if len(plot_snippet) > 170:
                            plot_snippet = plot_snippet[:167] + "..."

                        imdb_link = movie.get("imdb_url")
                        imdb_btn_html = f'<a href="{imdb_link}" target="_blank" class="imdb-btn">⭐ View on IMDb</a>' if imdb_link else ''

                        st.markdown(f"""
                        <div class="movie-card">
                            <div class="poster-wrap">
                                {poster_html}
                            </div>
                            <div class="card-content">
                                <h3 class="card-title">{movie['title']}</h3>
                                <div class="meta-badges">
                                    <span class="score-badge">🎯 {score_val}% Match</span>
                                    <span class="year-badge">📅 {year_val}</span>
                                    {rating_html}
                                </div>
                                <div style="margin-bottom: 0.5rem;">
                                    {genres_html}
                                </div>
                                <p class="plot-text">{plot_snippet}</p>
                                {imdb_btn_html}
                            </div>
                        </div>
                        """, unsafe_allow_html=True)

                        # "More Like This" interactive button
                        if st.button(f"✨ More like this", key=f"more_{idx}", use_container_width=True):
                            st.session_state.search_query = f"Movies with themes and plot similar to {movie['title']}"
                            st.rerun()

                        st.markdown("<div style='margin-bottom: 1rem;'></div>", unsafe_allow_html=True)

        except Exception as e:
            st.error(f"❌ Error obtaining recommendations: {str(e)}")

else:
    # Empty State Guide
    st.info("👆 Type any movie description above or click one of the quick inspiration chips to get instant vector-matched recommendations.")
