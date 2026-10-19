import React, { useState, useEffect, useMemo } from 'react';
import './App.css';
import { 
  Sparkles, 
  Search, 
  X, 
  Film, 
  Star, 
  Calendar, 
  Clock, 
  Bookmark, 
  BookmarkCheck, 
  ExternalLink, 
  Info, 
  Filter, 
  SlidersHorizontal,
  TrendingUp,
  Play,
  Tv,
  ChevronLeft,
  ChevronRight,
  Flame
} from 'lucide-react';

const API_BASE = (() => {
  if (typeof window === 'undefined') return 'http://127.0.0.1:8000';
  if (window.location.port === '5173') return '/api';
  if (window.location.port === '8000') return '';
  return 'http://127.0.0.1:8000';
})();


export default function App() {
  const [query, setQuery] = useState('');
  const [activeQuery, setActiveQuery] = useState('');
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  
  // Settings, Filters & Pagination
  const [genres, setGenres] = useState(['All']);
  const [selectedGenre, setSelectedGenre] = useState('All');
  const [sortBy, setSortBy] = useState('match'); // 'match' | 'rating' | 'year'
  const [currentPage, setCurrentPage] = useState(1);
  const MOVIES_PER_PAGE = 12;
  const FETCH_COUNT = 36;
  
  // Backend Diagnostics
  const [backendHealth, setBackendHealth] = useState({ live: false, data: null });
  
  // Modal State
  const [selectedMovie, setSelectedMovie] = useState(null);
  
  // Watchlist (persisted in localStorage)
  const [watchlist, setWatchlist] = useState(() => {
    try {
      const saved = localStorage.getItem('cinematchez_watchlist') || localStorage.getItem('cinematch_watchlist');
      return saved ? JSON.parse(saved) : [];
    } catch {
      return [];
    }
  });

  // Active View Mode & Trending State
  const [viewMode, setViewMode] = useState('trending'); // 'trending' | 'recommendations' | 'watchlist'
  const [trendingTimeWindow, setTrendingTimeWindow] = useState('week'); // 'week' | 'month'
  const [trendingMovies, setTrendingMovies] = useState([]);
  const [trendingLoading, setTrendingLoading] = useState(false);
  const [trendingSource, setTrendingSource] = useState('Live Charts');
  const [trendingUpdatedAt, setTrendingUpdatedAt] = useState('');

  // Save watchlist to localStorage
  useEffect(() => {
    try {
      localStorage.setItem('cinematchez_watchlist', JSON.stringify(watchlist));
    } catch (e) {
      console.error('Watchlist save error:', e);
    }
  }, [watchlist]);

  // Initial Load: Check Health, Fetch Genres & Load Trending Movies
  useEffect(() => {
    checkHealth();
    loadGenres();
    loadTrending('week', FETCH_COUNT);
  }, []);

  const loadTrending = async (window = 'week', count = FETCH_COUNT) => {
    setViewMode('trending');
    setTrendingTimeWindow(window);
    setCurrentPage(1);
    setTrendingLoading(true);
    setError(null);

    try {
      const res = await fetch(`${API_BASE}/trending?time_window=${window}&limit=${count}`);
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `Server error: ${res.status}`);
      }
      const data = await res.json();
      setTrendingMovies(data.movies || []);
      setTrendingSource(data.source || 'Live Charts');
      setTrendingUpdatedAt(data.updated_at || '');
    } catch (err) {
      console.error('Error loading trending movies:', err);
      setError(err.message || 'Failed to load trending movies.');
    } finally {
      setTrendingLoading(false);
    }
  };

  // Keyboard shortcut: Escape to close modal
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') setSelectedMovie(null);
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  const checkHealth = async () => {
    try {
      const res = await fetch(`${API_BASE}/health`);
      if (res.ok) {
        const data = await res.json();
        setBackendHealth({ live: true, data });
      } else {
        setBackendHealth({ live: false, data: null });
      }
    } catch {
      setBackendHealth({ live: false, data: null });
    }
  };

  const loadGenres = async () => {
    try {
      const res = await fetch(`${API_BASE}/genres`);
      if (res.ok) {
        const data = await res.json();
        if (data.genres) setGenres(data.genres);
      }
    } catch (err) {
      console.warn('Could not fetch genres:', err);
    }
  };

  const handleRecommend = async (searchPrompt, count = FETCH_COUNT, genre = selectedGenre, displayLabel = null) => {
    const textToSearch = (searchPrompt !== undefined ? searchPrompt : query).trim();
    if (!textToSearch) return;

    setViewMode('recommendations');
    setCurrentPage(1);
    setLoading(true);
    setError(null);
    setActiveQuery(displayLabel || textToSearch);

    try {
      const res = await fetch(`${API_BASE}/recommend`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: textToSearch,
          top_k: count,
          genre_filter: genre === 'All' ? null : genre
        })
      });

        if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `Server error: ${res.status}`);
      }

      const data = await res.json();
      setResults(data.recommendations || []);
    } catch (err) {
      console.error(err);
      setError(err.message || 'Failed to fetch movie recommendations.');
    } finally {
      setLoading(false);
    }
  };

  const handleFindSimilar = (movie) => {
    if (!movie) return;
    setSelectedMovie(null);
    window.scrollTo({ top: 380, behavior: 'smooth' });

    // Combine title, genres, and plot for deep semantic matching
    const genresStr = (movie.genres || []).join(' ');
    const plotSnippet = movie.plot && movie.plot !== 'N/A' ? movie.plot : '';
    const semanticQuery = `${movie.title} ${genresStr} ${plotSnippet}`.trim();

    setQuery(movie.title);
    handleRecommend(semanticQuery, FETCH_COUNT, 'All', `Similar to "${movie.title}"`);
  };

  const getTrailerUrl = (movie) => {
    if (!movie) return '#';
    const queryStr = `${movie.title} ${movie.year || ''} official trailer`;
    return `https://www.youtube.com/results?search_query=${encodeURIComponent(queryStr)}`;
  };

  const toggleWatchlist = (movie, e) => {
    if (e) e.stopPropagation();
    setWatchlist(prev => {
      const exists = prev.some(m => m.raw_title === movie.raw_title);
      if (exists) {
        return prev.filter(m => m.raw_title !== movie.raw_title);
      } else {
        return [...prev, movie];
      }
    });
  };

  const isMovieInWatchlist = (movie) => {
    return watchlist.some(m => m.raw_title === movie.raw_title);
  };

  // Sort movies according to selected sort option
  const sortedMovies = useMemo(() => {
    let sourceList = [];
    if (viewMode === 'watchlist') sourceList = watchlist;
    else if (viewMode === 'trending') sourceList = trendingMovies;
    else sourceList = results;

    // In trending view sorted by match, retain exact #1, #2, #3 chart ranks!
    if (viewMode === 'trending' && sortBy === 'match') {
      return [...sourceList].sort((a, b) => (a.rank || 999) - (b.rank || 999));
    }

    return [...sourceList].sort((a, b) => {
      if (sortBy === 'rating') {
        const rA = parseFloat(a.imdb_rating) || 0;
        const rB = parseFloat(b.imdb_rating) || 0;
        return rB - rA;
      }
      if (sortBy === 'year') {
        const yA = parseInt(a.year) || 0;
        const yB = parseInt(b.year) || 0;
        return yB - yA;
      }
      // default: similarity match percentage
      return (b.match_percentage || 0) - (a.match_percentage || 0);
    });
  }, [results, watchlist, trendingMovies, viewMode, sortBy]);

  // Symmetrical Pagination: exactly 12 movies per page
  const totalPages = Math.max(1, Math.ceil(sortedMovies.length / MOVIES_PER_PAGE));
  const paginatedMovies = useMemo(() => {
    const start = (currentPage - 1) * MOVIES_PER_PAGE;
    return sortedMovies.slice(start, start + MOVIES_PER_PAGE);
  }, [sortedMovies, currentPage]);

  const handlePageChange = (page) => {
    if (page < 1 || page > totalPages || page === currentPage) return;
    setCurrentPage(page);
    const anchor = document.getElementById('results-header-anchor');
    if (anchor) {
      anchor.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  // Quick Inspiration Prompts
  const inspirationPrompts = [
    { label: "🌌 Space & Wormholes", prompt: "interstellar deep space exploration and wormholes" },
    { label: "🕵️ Gritty Crime Noir", prompt: "dark gritty crime detective neo-noir murder mystery" },
    { label: "🤖 Cyberpunk AI & Androids", prompt: "cyberpunk futuristic robots androids artificial intelligence" },
    { label: "🧠 Mind-Bending Thriller", prompt: "psychological thriller mind-bending dream loops reality mystery" },
    { label: "😂 Nostalgic 90s Comedy", prompt: "hilarious heartwarming nostalgic 90s family comedy" },
    { label: "🏰 Epic Fantasy & Magic", prompt: "epic medieval dark fantasy sword and magic kingdom quest" }
  ];

  return (
    <div className="app-container">
      {/* Navbar */}
      <header className="navbar">
        <div className="navbar-inner">
          <a href="#" className="brand" onClick={() => loadTrending('week')}>
            <div className="brand-icon-wrapper">
              <Film size={22} color="#ffffff" />
            </div>
            <div>
              <span className="brand-title">CineMatchez</span>
            </div>
            <span className="brand-badge">Vector 2.0</span>
          </a>

          <div className="navbar-actions">
            {/* View Mode Switcher Tabs */}
            <div className="nav-mode-tabs">
              <button 
                type="button"
                className={`nav-mode-tab ${viewMode === 'trending' ? 'trending-active' : ''}`}
                onClick={() => {
                  setViewMode('trending');
                  if (trendingMovies.length === 0) loadTrending('week');
                }}
              >
                <Flame size={15} />
                <span>Most Watched</span>
              </button>

              <button 
                type="button"
                className={`nav-mode-tab ${viewMode === 'recommendations' ? 'active' : ''}`}
                onClick={() => {
                  setViewMode('recommendations');
                  if (results.length === 0) {
                    handleRecommend("space exploration and mind bending paradox", FETCH_COUNT, selectedGenre);
                  }
                }}
              >
                <Sparkles size={15} />
                <span>AI Vibe Match</span>
              </button>
            </div>

            <div className="status-pill" title="FastAPI & Pinecone Vector Index Status">
              <span className={`status-dot ${backendHealth.live ? '' : 'offline'}`} />
              <span>
                {backendHealth.live 
                  ? `${backendHealth.data?.total_catalog_movies?.toLocaleString() || '9,737'} Movies Active`
                  : 'Backend Offline'}
              </span>
            </div>

            <button 
              type="button"
              className={`nav-watchlist-btn ${viewMode === 'watchlist' ? 'active' : ''}`}
              onClick={() => setViewMode(prev => prev === 'watchlist' ? 'trending' : 'watchlist')}
            >
              <Bookmark size={16} />
              <span>My Watchlist</span>
              <span className="nav-watchlist-count">{watchlist.length}</span>
            </button>
          </div>
        </div>
      </header>

      {/* Main Content Area */}
      <main className="main-content">
        {/* Hero Section */}
        <section className="hero-section">
          <div className="hero-pill">
            <Sparkles size={14} color="#818cf8" />
            <span>384-Dimensional AI Semantic Recommendation Engine</span>
          </div>
          
          <h1 className="hero-title">
            <span className="gradient-text">Describe the Vibe,</span><br />
            Discover Your Next Film.
          </h1>
          
          <p className="hero-subtitle">
            Don't get trapped in cookie-cutter genre boxes. Describe the atmosphere, theme, or concept you're craving in plain English — our vector AI instantly uncovers the closest matches from thousands of films.
          </p>

          {/* Smart Floating Search Bar */}
          <div className="search-wrapper">
            <form 
              className="search-box"
              onSubmit={(e) => {
                e.preventDefault();
                handleRecommend(query, FETCH_COUNT, selectedGenre);
              }}
            >
              <div className="search-icon-adornment">
                <Search size={20} />
              </div>

              <input
                type="text"
                className="search-input"
                id="movie-search-input"
                placeholder="e.g., A suspenseful thriller about parallel universes, lucid dreams, or time loops..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />

              {query && (
                <button
                  type="button"
                  className="search-clear-btn"
                  onClick={() => setQuery('')}
                  title="Clear"
                >
                  <X size={18} />
                </button>
              )}

              <button
                type="submit"
                className="search-submit-btn"
                disabled={loading || !query.trim()}
              >
                <Sparkles size={16} />
                <span>{loading ? 'Computing...' : 'Recommend'}</span>
              </button>
            </form>
          </div>

          {/* Inspiration Quick Chips */}
          <div className="inspiration-chips-container">
            <div className="inspiration-title">⚡ Quick Inspiration Themes</div>
            <div className="chips-grid">
              {inspirationPrompts.map((item, idx) => (
                <button
                  key={idx}
                  className={`chip-btn ${query === item.prompt ? 'active' : ''}`}
                  onClick={() => {
                    setQuery(item.prompt);
                    handleRecommend(item.prompt, FETCH_COUNT, selectedGenre);
                  }}
                >
                  <span>{item.label}</span>
                </button>
              ))}
            </div>
          </div>
        </section>

        {/* Toolbar: Filters & Controls */}
        <section className="controls-bar">
          <div className="controls-left">
            {viewMode === 'trending' && (
              <div className="time-window-toggle">
                <button 
                  type="button"
                  className={`time-window-btn ${trendingTimeWindow === 'week' ? 'active' : ''}`}
                  onClick={() => loadTrending('week')}
                  title="Most watched films globally this week"
                >
                  <Flame size={13} />
                  <span>This Week</span>
                </button>
                <button 
                  type="button"
                  className={`time-window-btn ${trendingTimeWindow === 'month' ? 'active' : ''}`}
                  onClick={() => loadTrending('month')}
                  title="Top watched films globally this month"
                >
                  <Calendar size={13} />
                  <span>This Month</span>
                </button>
              </div>
            )}

            <div className="control-group">
              <Filter size={15} color="#94a3b8" />
              <span className="control-label">Genre Filter:</span>
              <select
                className="custom-select"
                value={selectedGenre}
                onChange={(e) => {
                  const val = e.target.value;
                  setSelectedGenre(val);
                  if (viewMode === 'recommendations' && activeQuery) {
                    handleRecommend(activeQuery, FETCH_COUNT, val);
                  }
                }}
              >
                {genres.map(g => (
                  <option key={g} value={g}>{g === 'All' ? 'All Genres' : g}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="controls-right">
            <div className="control-group">
              <SlidersHorizontal size={15} color="#94a3b8" />
              <span className="control-label">Sort by:</span>
              <select
                className="custom-select"
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
              >
                <option value="match">{viewMode === 'trending' ? 'Chart Rank (#1 Top)' : 'Semantic Match (%)'}</option>
                <option value="rating">IMDb Rating</option>
                <option value="year">Release Year (Newest)</option>
              </select>
            </div>
          </div>
        </section>

        {/* Results Header */}
        <div className="results-header" id="results-header-anchor">
          <div>
            <h2 className="results-title">
              {viewMode === 'watchlist' ? (
                <>📌 Your Watchlist</>
              ) : viewMode === 'trending' ? (
                <>🔥 Most Watched Movies ({trendingTimeWindow === 'week' ? 'This Week' : 'This Month'})</>
              ) : activeQuery ? (
                <>🎯 Recommendations for: <span className="results-query-highlight">"{activeQuery}"</span></>
              ) : (
                <>✨ Featured Recommendations</>
              )}
            </h2>
            {viewMode === 'trending' && (
              <p className="trending-subtitle">
                <span>Updated continuously from global streaming & box office charts</span>
                {trendingSource && <span className="trending-source-badge">• {trendingSource}</span>}
              </p>
            )}
          </div>
          <span className="results-count-badge">
            {viewMode === 'watchlist' 
              ? `${sortedMovies.length} movies saved` 
              : `Page ${currentPage} of ${totalPages} (${sortedMovies.length} total)`}
          </span>
        </div>

        {/* Error Alert */}
        {error && (
          <div style={{
            background: 'rgba(244, 63, 94, 0.15)',
            border: '1px solid rgba(244, 63, 94, 0.4)',
            color: '#fecdd3',
            padding: '1rem 1.25rem',
            borderRadius: '12px',
            marginBottom: '2rem'
          }}>
            <strong>Error:</strong> {error}
          </div>
        )}

        {/* Watchlist Empty View */}
        {viewMode === 'watchlist' && sortedMovies.length === 0 && (
          <div className="watchlist-empty-state">
            <Bookmark className="watchlist-empty-icon" />
            <h3 style={{ fontSize: '1.25rem', marginBottom: '0.5rem' }}>Your watchlist is empty</h3>
            <p style={{ color: '#94a3b8', maxWidth: '420px', margin: '0 auto 1.5rem' }}>
              Click the bookmark icon on any movie card to save your favorite picks here for later.
            </p>
            <button 
              className="search-submit-btn" 
              style={{ margin: '0 auto' }}
              onClick={() => setViewMode('recommendations')}
            >
              Browse Recommendations
            </button>
          </div>
        )}

        {/* Movie Grid (Strict 12 Symmetrical Recommendations) */}
        <div className="movies-grid">
          {(viewMode === 'trending' ? trendingLoading : loading) ? (
            // Shimmer Skeleton Loaders preserving exact 2:3 proportions
            Array.from({ length: MOVIES_PER_PAGE }).map((_, i) => (
              <div key={i} className="skeleton-card">
                <div className="skeleton-poster skeleton-shimmer" />
                <div className="skeleton-body">
                  <div className="skeleton-line title skeleton-shimmer" />
                  <div className="skeleton-line tags skeleton-shimmer" />
                  <div className="skeleton-line text skeleton-shimmer" />
                  <div className="skeleton-line text-short skeleton-shimmer" />
                </div>
              </div>
            ))
          ) : (
            paginatedMovies.map((movie) => {
              const inWatchlist = isMovieInWatchlist(movie);
              const matchPct = movie.match_percentage || 0;

              return (
                <div 
                  key={movie.raw_title} 
                  className="movie-card"
                  onClick={() => setSelectedMovie(movie)}
                  style={{ cursor: 'pointer' }}
                >
                  {/* Poster Area with Strict 2:3 Proportion */}
                  <div className="poster-container">
                    {movie.poster ? (
                      <img 
                        src={movie.poster} 
                        alt={movie.title}
                        className="poster-image"
                        loading="lazy"
                        onError={(e) => {
                          e.target.style.display = 'none';
                          e.target.nextSibling.style.display = 'flex';
                        }}
                      />
                    ) : null}

                    <div 
                      className="poster-fallback" 
                      style={{ display: movie.poster ? 'none' : 'flex' }}
                    >
                      <Film className="poster-fallback-icon" />
                      <span className="poster-fallback-text">{movie.title}</span>
                    </div>

                    <div className="poster-gradient-bottom" />

                    {/* Top Floating Badges */}
                    <div className="poster-top-bar">
                      {movie.trend_badge ? (
                        <div className={`trend-badge rank-${Math.min(movie.rank || 4, 4)}`}>
                          <Flame size={12} />
                          <span>{movie.trend_badge}</span>
                        </div>
                      ) : (
                        <div className={`match-badge ${matchPct >= 80 ? 'high' : 'mid'}`}>
                          <TrendingUp size={12} />
                          <span>{matchPct}% Match</span>
                        </div>
                      )}

                      <button
                        className={`watchlist-btn ${inWatchlist ? 'active' : ''}`}
                        onClick={(e) => toggleWatchlist(movie, e)}
                        title={inWatchlist ? "Remove from Watchlist" : "Save to Watchlist"}
                      >
                        {inWatchlist ? <BookmarkCheck size={16} /> : <Bookmark size={16} />}
                      </button>
                    </div>

                    {/* Bottom Floating Badges on Poster */}
                    <div className="poster-bottom-meta">
                      {movie.imdb_rating && (
                        <div className="meta-pill imdb">
                          <Star size={13} fill="#fbbf24" strokeWidth={0} />
                          <span>{movie.imdb_rating}</span>
                        </div>
                      )}
                      {movie.year && (
                        <div className="meta-pill year">
                          <Calendar size={12} />
                          <span>{movie.year}</span>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Card Content Body */}
                  <div className="card-body">
                    <h3 className="card-title" title={movie.title}>
                      {movie.title}
                    </h3>

                    {movie.genres && movie.genres.length > 0 && (
                      <div className="card-genres">
                        {movie.genres.slice(0, 3).map((g, i) => (
                          <span key={i} className="genre-tag">{g}</span>
                        ))}
                      </div>
                    )}

                    <p className="card-plot">
                      {movie.plot || "No synopsis available for this film."}
                    </p>

                    {/* Card Actions Footer */}
                    <div className="card-footer" onClick={(e) => e.stopPropagation()}>
                      <button 
                        type="button"
                        className="detail-btn"
                        onClick={() => setSelectedMovie(movie)}
                      >
                        <Info size={14} />
                        <span>Details</span>
                      </button>

                      <button 
                        type="button"
                        className="card-similar-btn"
                        onClick={() => handleFindSimilar(movie)}
                        title="Discover movies with similar mood and plot"
                      >
                        <Sparkles size={13} />
                        <span>Similar</span>
                      </button>

                      {movie.imdb_url && (
                        <a 
                          href={movie.imdb_url} 
                          target="_blank" 
                          rel="noopener noreferrer"
                          className="imdb-link-btn"
                          title="Open on IMDb"
                        >
                          <span>IMDb</span>
                          <ExternalLink size={12} />
                        </a>
                      )}
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Symmetrical Pagination Controls */}
        {!loading && totalPages > 1 && (
          <div className="pagination-wrapper">
            <div className="pagination-info">
              Showing <span>{(currentPage - 1) * MOVIES_PER_PAGE + 1}–{Math.min(currentPage * MOVIES_PER_PAGE, sortedMovies.length)}</span> of <span>{sortedMovies.length}</span> recommendations (12 per page)
            </div>
            <div className="pagination-bar">
              <button
                type="button"
                className="pagination-btn nav-btn"
                onClick={() => handlePageChange(currentPage - 1)}
                disabled={currentPage === 1}
                aria-label="Previous Page"
              >
                <ChevronLeft size={16} />
                <span>Prev</span>
              </button>
              
              <div className="pagination-numbers">
                {Array.from({ length: totalPages }, (_, i) => i + 1).map((pageNum) => (
                  <button
                    key={pageNum}
                    type="button"
                    className={`pagination-number-btn ${currentPage === pageNum ? 'active' : ''}`}
                    onClick={() => handlePageChange(pageNum)}
                    aria-label={`Go to page ${pageNum}`}
                  >
                    {pageNum}
                  </button>
                ))}
              </div>

              <button
                type="button"
                className="pagination-btn nav-btn"
                onClick={() => handlePageChange(currentPage + 1)}
                disabled={currentPage === totalPages}
                aria-label="Next Page"
              >
                <span>Next</span>
                <ChevronRight size={16} />
              </button>
            </div>
          </div>
        )}
      </main>

      {/* Movie Detail Modal Dialog */}
      {selectedMovie && (
        <div className="modal-overlay" onClick={() => setSelectedMovie(null)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <button 
              className="modal-close-btn" 
              onClick={() => setSelectedMovie(null)}
              title="Close (Esc)"
            >
              <X size={20} />
            </button>

            {/* Modal Left: Poster */}
            <div className="modal-poster-wrap">
              {selectedMovie.poster ? (
                <img 
                  src={selectedMovie.poster} 
                  alt={selectedMovie.title}
                  className="modal-poster-img"
                />
              ) : (
                <div className="poster-fallback" style={{ height: '100%' }}>
                  <Film size={64} style={{ opacity: 0.3 }} />
                  <p>{selectedMovie.title}</p>
                </div>
              )}
            </div>

            {/* Modal Right: Movie Details */}
            <div className="modal-body">
              <h2 className="modal-title">{selectedMovie.title}</h2>

              <div className="modal-meta-row">
                {selectedMovie.trend_badge ? (
                  <div className={`trend-badge rank-${Math.min(selectedMovie.rank || 4, 4)}`}>
                    <Flame size={13} />
                    <span>{selectedMovie.trend_badge}</span>
                  </div>
                ) : (
                  <div className="match-badge high">
                    <TrendingUp size={13} />
                    <span>{selectedMovie.match_percentage}% Semantic Match</span>
                  </div>
                )}

                {selectedMovie.imdb_rating && (
                  <div className="meta-pill imdb">
                    <Star size={14} fill="#fbbf24" strokeWidth={0} />
                    <span>IMDb {selectedMovie.imdb_rating}/10</span>
                  </div>
                )}

                {selectedMovie.year && (
                  <div className="meta-pill year">
                    <Calendar size={13} />
                    <span>{selectedMovie.year}</span>
                  </div>
                )}

                {selectedMovie.runtime && (
                  <div className="meta-pill" style={{ color: '#94a3b8' }}>
                    <Clock size={13} />
                    <span>{selectedMovie.runtime}</span>
                  </div>
                )}
              </div>

              {selectedMovie.genres && selectedMovie.genres.length > 0 && (
                <div className="modal-genres">
                  {selectedMovie.genres.map((g, i) => (
                    <span key={i} className="genre-tag" style={{ fontSize: '0.8rem', padding: '0.25rem 0.65rem' }}>
                      {g}
                    </span>
                  ))}
                </div>
              )}

              <div className="modal-synopsis-title">Storyline & Synopsis</div>
              <p className="modal-plot">
                {selectedMovie.plot || "No extended synopsis available for this film."}
              </p>

              <div className="modal-info-grid">
                <div className="modal-info-item">
                  <h4>Director</h4>
                  <p>{selectedMovie.director || "Unknown"}</p>
                </div>
                <div className="modal-info-item">
                  <h4>Cast</h4>
                  <p>{selectedMovie.actors || "Unknown"}</p>
                </div>
              </div>

              {/* Where to Watch / Live Streaming Availability Guide */}
              <div className="streaming-section live-guide-card">
                <div className="streaming-live-content">
                  <div className="streaming-live-icon">
                    <Tv size={20} color="#818cf8" />
                  </div>
                  <div className="streaming-live-text">
                    <h4>Where to Watch</h4>
                    <p>Check live streaming, subscription, and rental availability</p>
                  </div>
                </div>
                <div className="streaming-live-actions">
                  <a
                    href={`https://www.justwatch.com/us/search?q=${encodeURIComponent(selectedMovie.title)}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="streaming-live-btn justwatch-btn"
                    title="Check live streaming availability on JustWatch"
                  >
                    <span>JustWatch Live Guide</span>
                    <ExternalLink size={13} />
                  </a>
                </div>
              </div>

              <div className="modal-footer">
                <a
                  href={getTrailerUrl(selectedMovie)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="modal-action-btn trailer-btn"
                  title="Watch official trailer on YouTube"
                >
                  <Play size={16} fill="currentColor" />
                  <span>Watch Trailer</span>
                </a>

                <button
                  type="button"
                  className="modal-action-btn similar-btn"
                  onClick={() => handleFindSimilar(selectedMovie)}
                  title="Discover films with similar plot, themes and mood"
                >
                  <Sparkles size={16} />
                  <span>Similar Movies</span>
                </button>

                <button
                  type="button"
                  className={`modal-action-btn watchlist-action-btn ${isMovieInWatchlist(selectedMovie) ? 'active' : ''}`}
                  onClick={() => toggleWatchlist(selectedMovie)}
                  title={isMovieInWatchlist(selectedMovie) ? "Remove from your watchlist" : "Save to your watchlist"}
                >
                  {isMovieInWatchlist(selectedMovie) ? <BookmarkCheck size={16} /> : <Bookmark size={16} />}
                  <span>
                    {isMovieInWatchlist(selectedMovie) ? 'In Watchlist' : 'Add to Watchlist'}
                  </span>
                </button>

                {selectedMovie.imdb_url && (
                  <a
                    href={selectedMovie.imdb_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="modal-action-btn imdb-btn"
                    title="View full film credits and reviews on IMDb"
                  >
                    <span>IMDb</span>
                    <ExternalLink size={15} />
                  </a>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Footer */}
      <footer className="footer">
        <div className="footer-inner">
          <div className="footer-tech-stack">
            <span>FastAPI</span> • 
            <span>Pinecone Vector DB</span> • 
            <span>SentenceTransformers (all-MiniLM-L6-v2)</span> • 
            <span>React + Vite</span>
          </div>
          <p>© 2026 CineMatchez — Semantic Movie Discovery Platform</p>
        </div>
      </footer>
    </div>
  );
}

