import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import axios from "axios";
import { api, buildApiUrl } from "../../config/api";
import { Search, X } from "lucide-react";
import style from "./SearchPage.module.css";
import { DEFAULT_AVATAR_URL } from "../../config/assets";
import { useAuth } from "../../config/auth";
import { Skeleton } from "../../Components/Skeleton";
import {
  readSearchHistory,
  writeSearchHistory,
} from "../../config/searchHistory.js";
import {
  TOPICS,
  matchTopicsByQuery,
  normalizeSlug,
  topicBySlug,
  topicDisplayName,
  topicTagStyle,
} from "../../config/topics";

const PEOPLE_SUGGESTION_LIMIT = 4;
const POST_SUGGESTION_LIMIT = 8;
const POST_RESULT_LIMIT = 50;

function normalizeText(value) {
  return String(value || "").trim().toLowerCase();
}

function getPostPreview(content) {
  const safeContent = String(content || "").trim();
  if (safeContent.length <= 120) {
    return safeContent;
  }
  return `${safeContent.slice(0, 120)}...`;
}

async function searchPeople(query, signal) {
  const { data } = await api.get("/api/v1/users", { params: { q: query }, signal });
  if (!Array.isArray(data)) throw new Error("Invalid users response");
  return data;
}

async function searchPosts(query, limit, signal) {
  const { data } = await api.get("/api/v1/search", { params: { q: query, limit }, signal });
  if (!Array.isArray(data)) throw new Error("Invalid search response");
  return data;
}

async function fetchTopicPosts(slug, limit, signal) {
  const { data } = await api.get(`/api/v1/topics/${encodeURIComponent(slug)}/posts`, {
    params: { limit },
    signal,
  });
  if (!Array.isArray(data)) throw new Error("Invalid topic posts response");
  return data;
}

function postSearchError(error) {
  const status = error.response?.status;
  return status === 401 ? "Bạn cần đăng nhập để tìm bài viết." :
    status === 400 ? "Câu tìm kiếm cần có từ 1 đến 2000 ký tự." :
      status === 503 ? "Dịch vụ tìm kiếm đang bận. Hãy thử lại." :
        "Không thể tìm bài viết lúc này.";
}

export default function SearchPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [topicCatalog, setTopicCatalog] = useState(TOPICS);
  const [showAllTopics, setShowAllTopics] = useState(false);
  const [selectedTopicSlug, setSelectedTopicSlug] = useState(() =>
    normalizeSlug(searchParams.get("topic") || "")
  );
  const [topicPosts, setTopicPosts] = useState([]);
  const [topicLoading, setTopicLoading] = useState(false);
  const [topicError, setTopicError] = useState("");
  const [suggestions, setSuggestions] = useState({ query: "", users: [], error: "" });
  const [searchedPeopleResults, setSearchedPeopleResults] = useState([]);
  const [peopleSearching, setPeopleSearching] = useState(false);
  const [postSuggestions, setPostSuggestions] = useState({
    query: "", posts: [], error: "", loading: false,
  });
  const [posts, setPosts] = useState([]);
  const [query, setQuery] = useState("");
  const [submittedQuery, setSubmittedQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState("");
  const [peopleError, setPeopleError] = useState("");
  const [needsLogin, setNeedsLogin] = useState(false);
  const activeRequest = useRef(null);
  const [isInputFocused, setIsInputFocused] = useState(false);
  const normalizedQuery = normalizeText(query);
  const { user, ready } = useAuth();
  const historyOwner = user?.id || "guest";

  const [historyByUser, setHistoryByUser] = useState({});

  const searchHistory = ready
    ? (historyByUser[historyOwner] ?? readSearchHistory(historyOwner))
    : [];

  const updateSearchHistory = (items) => {
    if (!ready) return;

    const next = writeSearchHistory(historyOwner, items);
    setHistoryByUser((current) => ({
      ...current,
      [historyOwner]: next,
    }));
  };

  useEffect(() => {
    if (!normalizedQuery) return;
    const request = new AbortController();
    const timeout = setTimeout(async () => {
      try {
        const users = await searchPeople(normalizedQuery, request.signal);
        if (!request.signal.aborted) {
          setSuggestions({ query: normalizedQuery, users, error: "" });
        }
      } catch (error) {
        if (!request.signal.aborted && !axios.isCancel(error)) {
          setSuggestions({
            query: normalizedQuery,
            users: [],
            error: "Chưa tìm được người dùng. Hãy thử lại.",
          });
        }
      }
    }, 300);
    return () => {
      clearTimeout(timeout);
      request.abort();
    };
  }, [normalizedQuery]);

  useEffect(() => {
    if (!normalizedQuery || !isInputFocused) return;
    const request = new AbortController();
    const timeout = setTimeout(async () => {
      setPostSuggestions({ query: normalizedQuery, posts: [], error: "", loading: true });
      try {
        const results = await searchPosts(normalizedQuery, POST_SUGGESTION_LIMIT, request.signal);
        if (!request.signal.aborted) {
          setPostSuggestions({ query: normalizedQuery, posts: results, error: "", loading: false });
        }
      } catch (error) {
        if (!request.signal.aborted && !axios.isCancel(error)) {
          setPostSuggestions({
            query: normalizedQuery, posts: [], error: postSearchError(error), loading: false,
          });
        }
      }
    }, 600);
    return () => {
      clearTimeout(timeout);
      request.abort();
    };
  }, [normalizedQuery, isInputFocused]);

  useEffect(() => () => activeRequest.current?.abort(), []);

  // Load live topic list with post counts for suggested topic chips.
  useEffect(() => {
    const controller = new AbortController();
    api
      .get("/api/v1/topics", { signal: controller.signal })
      .then(({ data }) => {
        if (controller.signal.aborted || !Array.isArray(data) || data.length === 0) return;
        setTopicCatalog(
          data.map((item) => {
            const preset = topicBySlug(item.slug);
            return {
              ...(preset || {}),
              slug: item.slug,
              label: item.label || item.slug.replace(/-/g, "_"),
              name: preset?.name || item.name,
              viName: preset?.viName || item.name,
              posts: typeof item.posts === "number" ? item.posts : 0,
            };
          })
        );
      })
      .catch(() => {});
    return () => controller.abort();
  }, []);

  // Sync ?topic=<slug> URL parameter into selectedTopicSlug.
  useEffect(() => {
    const paramSlug = normalizeSlug(searchParams.get("topic") || "");
    setSelectedTopicSlug(paramSlug);
  }, [searchParams]);

  // Fetch posts whenever a topic chip is active.
  useEffect(() => {
    if (!selectedTopicSlug) {
      setTopicPosts([]);
      setTopicLoading(false);
      setTopicError("");
      return;
    }
    const controller = new AbortController();
    setTopicLoading(true);
    setTopicError("");
    fetchTopicPosts(selectedTopicSlug, POST_RESULT_LIMIT, controller.signal)
      .then((rows) => {
        if (!controller.signal.aborted) setTopicPosts(rows);
      })
      .catch((error) => {
        if (!controller.signal.aborted && !axios.isCancel(error)) {
          setTopicError("Unable to load posts for this topic right now.");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setTopicLoading(false);
      });
    return () => controller.abort();
  }, [selectedTopicSlug]);

  const matchedTopics = useMemo(
    () => matchTopicsByQuery(query, topicCatalog),
    [query, topicCatalog]
  );
  const selectedTopic = useMemo(
    () => topicCatalog.find((t) => t.slug === selectedTopicSlug) || topicBySlug(selectedTopicSlug),
    [topicCatalog, selectedTopicSlug]
  );
  const visibleTopicChips = showAllTopics ? topicCatalog : topicCatalog.slice(0, 8);

  const selectTopic = (slug) => {
    const clean = normalizeSlug(slug);
    const next = clean === selectedTopicSlug ? "" : clean;
    setSelectedTopicSlug(next);
    setIsInputFocused(false);
    if (next) {
      setQuery("");
      setSubmittedQuery("");
      setPosts([]);
      setSearchedPeopleResults([]);
      setSearchError("");
      setSearchParams({ topic: next }, { replace: true });
    } else {
      setSearchParams({}, { replace: true });
    }
  };

  const peopleSuggestions = suggestions.query === normalizedQuery
    ? suggestions.users.slice(0, PEOPLE_SUGGESTION_LIMIT)
    : [];
  const suggestionError = suggestions.query === normalizedQuery ? suggestions.error : "";
  const suggestedPosts = postSuggestions.query === normalizedQuery ? postSuggestions.posts : [];
  const postSuggestionError = postSuggestions.query === normalizedQuery ? postSuggestions.error : "";
  const postSuggestionsLoading = postSuggestions.query === normalizedQuery && postSuggestions.loading;

  const searchedPostResults = posts;

  const showSuggestions =
    !!normalizedQuery &&
    isInputFocused &&
    (matchedTopics.length > 0 || peopleSuggestions.length > 0 || !!suggestionError ||
      suggestedPosts.length > 0 || !!postSuggestionError || postSuggestionsLoading);

  const runSearch = async (rawQuery) => {
    const safeQuery = rawQuery.trim();
    activeRequest.current?.abort();
    setSelectedTopicSlug("");
    if (searchParams.get("topic")) setSearchParams({}, { replace: true });
    setSearchedPeopleResults([]);
    setPeopleError("");
    setPeopleSearching(false);
    setPosts([]);
    setSearchError("");
    setNeedsLogin(false);
    setSearching(false);
    setSubmittedQuery(safeQuery);
    setIsInputFocused(false);
    if (!safeQuery) {
      return;
    }
    updateSearchHistory([safeQuery, ...searchHistory]);
    const request = new AbortController();
    activeRequest.current = request;
    setPeopleSearching(true);
    searchPeople(safeQuery, request.signal)
      .then((users) => {
        if (!request.signal.aborted) setSearchedPeopleResults(users);
      })
      .catch((error) => {
        if (!request.signal.aborted && !axios.isCancel(error)) {
          setPeopleError("Không thể tìm người dùng lúc này. Hãy thử lại.");
        }
      })
      .finally(() => {
        if (activeRequest.current === request) setPeopleSearching(false);
      });
    setSearching(true);
    const topicHits = matchTopicsByQuery(safeQuery, topicCatalog);
    const primaryTopic = topicHits[0] || null;
    try {
      const [topicRes, semanticRes] = await Promise.allSettled([
        primaryTopic
          ? fetchTopicPosts(primaryTopic.slug, POST_RESULT_LIMIT, request.signal)
          : Promise.resolve([]),
        searchPosts(safeQuery, POST_RESULT_LIMIT, request.signal),
      ]);
      if (request.signal.aborted) return;

      const byTopic = topicRes.status === "fulfilled" ? topicRes.value : [];
      const bySemantic = semanticRes.status === "fulfilled" ? semanticRes.value : [];
      const merged = [];
      const seen = new Set();
      for (const item of [...byTopic, ...bySemantic]) {
        if (item?.id && !seen.has(item.id)) {
          seen.add(item.id);
          merged.push(item);
        }
      }
      setPosts(merged);

      if (merged.length === 0 && semanticRes.status === "rejected") {
        const error = semanticRes.reason;
        const status = error?.response?.status;
        setNeedsLogin(status === 401);
        setSearchError(postSearchError(error));
      }
    } finally {
      if (activeRequest.current === request) setSearching(false);
    }
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    void runSearch(query);
  };

  const handleClear = () => {
    activeRequest.current?.abort();
    activeRequest.current = null;
    setSearchedPeopleResults([]);
    setPeopleError("");
    setPeopleSearching(false);
    setSuggestions({ query: "", users: [], error: "" });
    setPostSuggestions({ query: "", posts: [], error: "", loading: false });
    setPosts([]);
    setSearching(false);
    setSearchError("");
    setNeedsLogin(false);
    setQuery("");
    setSubmittedQuery("");
    setSelectedTopicSlug("");
    if (searchParams.get("topic")) setSearchParams({}, { replace: true });
    setIsInputFocused(false);
  };

  const handleOpenProfile = (userId, fromSuggestion = false) => {
    if (fromSuggestion) updateSearchHistory([query, ...searchHistory]);
    navigate(`/search/user/${userId}`);
  };

  const handleOpenPost = (postId, fromSuggestion = false) => {
    if (fromSuggestion) updateSearchHistory([query, ...searchHistory]);
    navigate(`/search/post/${postId}`);
  };

  return (
    <div className={style.searchPage}>
      <div className={style.header}>
        <h1>Search</h1>
      </div>

      <form className={style.searchForm} onSubmit={handleSubmit}>
        <div className={style.searchInputWrapper}>
          <Search size={18} className={style.searchIcon} />
          <input
            type="text"
            value={query}
            placeholder="Search posts, people, or topics (e.g. Food, Study, Travel...)"
            maxLength={2000}
            className={style.searchInput}
            onChange={(event) => {
              setQuery(event.target.value);
              if (selectedTopicSlug && event.target.value.trim()) {
                setSelectedTopicSlug("");
                setSearchParams({}, { replace: true });
              }
            }}
            onFocus={() => setIsInputFocused(true)}
          />
          {query && (
            <button
              type="button"
              className={style.clearButton}
              onClick={handleClear}
              aria-label="Clear search"
            >
              <X size={16} />
            </button>
          )}
        </div>

        {/* Suggested topic chips right below search bar */}
        <div className={style.topicBar} aria-label="Suggested topics">
          {visibleTopicChips.map((topic) => {
            const active = selectedTopicSlug === topic.slug;
            return (
              <button
                key={topic.slug}
                type="button"
                className={`${style.topicChip} ${active ? style.topicChipActive : ""}`}
                style={topicTagStyle(topic.slug)}
                aria-pressed={active}
                onClick={() => selectTopic(topic.slug)}
              >
                <span>#{topicDisplayName(topic.slug, topic.name)}</span>
                {typeof topic.posts === "number" && topic.posts > 0 && (
                  <small className={style.topicCount}>{topic.posts}</small>
                )}
              </button>
            );
          })}
          {topicCatalog.length > 8 && (
            <button
              type="button"
              className={style.moreTopicsBtn}
              onClick={() => setShowAllTopics((prev) => !prev)}
            >
              {showAllTopics ? "Show less" : `Show all (${topicCatalog.length})`}
            </button>
          )}
        </div>
      </form>

      <div className={style.body}>
        {showSuggestions && (
          <div className={style.suggestionsPanel}>
            {matchedTopics.length > 0 && (
              <SearchSection
                title="Topics"
                count={matchedTopics.length}
                emptyMessage=""
              >
                <div className={style.matchedTopicsRow}>
                  {matchedTopics.map((topic) => (
                    <button
                      key={topic.slug}
                      type="button"
                      className={style.topicChip}
                      style={topicTagStyle(topic.slug)}
                      onMouseDown={(event) => event.preventDefault()}
                      onClick={() => selectTopic(topic.slug)}
                    >
                      <span>#{topicDisplayName(topic.slug, topic.name)}</span>
                      {typeof topic.posts === "number" && topic.posts > 0 && (
                        <small className={style.topicCount}>{topic.posts} posts</small>
                      )}
                    </button>
                  ))}
                </div>
              </SearchSection>
            )}
            <SearchSection
              title="People"
              count={peopleSuggestions.length}
              emptyMessage={suggestionError || "No matching people suggestions."}
            >
              {peopleSuggestions.map((user) => (
                <button
                  type="button"
                  key={user.id}
                  className={style.resultItem}
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => handleOpenProfile(user.id, true)}
                >
                  <img
                    src={user.userAvatarUrl || DEFAULT_AVATAR_URL}
                    alt={user.username || user.fullname || "User avatar"}
                    className={style.avatar}
                  />
                  <div className={style.resultTextGroup}>
                    <strong>{user.fullname || user.username || "Unknown user"}</strong>
                    <span>@{user.username || "unknown"}</span>
                  </div>
                </button>
              ))}
            </SearchSection>
            <SearchSection
              title="Posts"
              count={suggestedPosts.length}
              loading={postSuggestionsLoading}
              emptyMessage={postSuggestionError || "Không có gợi ý bài viết phù hợp."}
            >
              {suggestedPosts.map((post) => (
                <PostResult key={post.id} post={post} onOpen={(postId) => handleOpenPost(postId, true)} />
              ))}
            </SearchSection>
          </div>
        )}

        {selectedTopicSlug ? (
          <div className={style.resultsPanel}>
            <div className={style.topicBanner}>
              <div>
                Showing posts in{" "}
                <span
                  className={style.topicChip}
                  style={topicTagStyle(selectedTopicSlug)}
                >
                  #{topicDisplayName(selectedTopicSlug, selectedTopic?.name)}
                </span>
              </div>
              <button
                type="button"
                className={style.clearTopicBtn}
                onClick={() => selectTopic("")}
              >
                Clear filter
              </button>
            </div>
            {topicError && <p role="alert">{topicError}</p>}
            {!topicError && (
              <SearchSection
                title={`${topicDisplayName(selectedTopicSlug, selectedTopic?.name)} posts`}
                count={topicPosts.length}
                loading={topicLoading}
                emptyMessage="No public posts found in this topic yet."
              >
                {topicPosts.map((post) => (
                  <PostResult key={post.id} post={post} onOpen={handleOpenPost} />
                ))}
              </SearchSection>
            )}
          </div>
        ) : (!normalizedQuery || !submittedQuery) ? (
          !normalizedQuery && searchHistory.length > 0 ? (
            <section className={style.historyPanel}>
              <div className={style.historyHeader}>
                <h2>Tìm kiếm gần đây</h2>

                <button
                  type="button"
                  onClick={() => updateSearchHistory([])}
                >
                  Xóa tất cả
                </button>
              </div>

              <ul className={style.historyList}>
                {searchHistory.map((term) => (
                  <li key={term} className={style.historyRow}>
                    <button
                      type="button"
                      className={style.historyQuery}
                      title={term}
                      onClick={() => {
                        setQuery(term);
                        void runSearch(term);
                      }}
                    >
                      🕘 {term}
                    </button>

                    <button
                      type="button"
                      className={style.historyRemove}
                      aria-label={`Xóa tìm kiếm ${term}`}
                      onClick={() => {
                        updateSearchHistory(
                          searchHistory.filter((item) => item !== term)
                        );
                      }}
                    >
                      <X size={16} />
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          ) : (
            <div className={style.emptyArea}>
              <p className={style.emptyTitle}>
                No search yet.
              </p>
              <span className={style.emptySubtitle}>
                Nhập tên người dùng hoặc câu tìm kiếm, rồi nhấn Enter.
              </span>
            </div>
          )
        ) : (
          <div className={style.resultsPanel}>
            <div className={style.resultSummary}>
              Results for <strong>"{submittedQuery}"</strong>
            </div>

            {matchedTopics.length > 0 && (
              <SearchSection
                title="Topics"
                count={matchedTopics.length}
                emptyMessage=""
              >
                <div className={style.matchedTopicsRow}>
                  {matchedTopics.map((topic) => (
                    <button
                      key={topic.slug}
                      type="button"
                      className={style.topicChip}
                      style={topicTagStyle(topic.slug)}
                      onClick={() => selectTopic(topic.slug)}
                    >
                      <span>#{topicDisplayName(topic.slug, topic.name)}</span>
                      {typeof topic.posts === "number" && topic.posts > 0 && (
                        <small className={style.topicCount}>{topic.posts} posts</small>
                      )}
                    </button>
                  ))}
                </div>
              </SearchSection>
            )}

            <SearchSection
              title="People"
              count={searchedPeopleResults.length}
              loading={peopleSearching}
              emptyMessage={peopleError || "Không tìm thấy người dùng phù hợp."}
            >
              {searchedPeopleResults.map((user) => (
                <button
                  type="button"
                  key={user.id}
                  className={style.resultItem}
                  onClick={() => handleOpenProfile(user.id)}
                >
                  <img
                    src={user.userAvatarUrl || DEFAULT_AVATAR_URL}
                    alt={user.username || user.fullname || "User avatar"}
                    className={style.avatar}
                  />
                  <div className={style.resultTextGroup}>
                    <strong>{user.fullname || user.username || "Unknown user"}</strong>
                    <span>@{user.username || "unknown"}</span>
                  </div>
                </button>
              ))}
            </SearchSection>

            {searchError && <p role="alert">{searchError}</p>}
            {needsLogin && <a href={buildApiUrl("/login")}>Đăng nhập backend</a>}
            {!searchError && (
              <SearchSection
                title="Posts"
                count={searchedPostResults.length}
                loading={searching}
                emptyMessage="No matching posts found."
              >
                {searchedPostResults.map((post) => (
                  <PostResult key={post.id} post={post} onOpen={handleOpenPost} />
                ))}
              </SearchSection>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function PostResult({ post, onOpen }) {
  return (
    <button
      type="button"
      className={style.resultItem}
      onMouseDown={(event) => event.preventDefault()}
      onClick={() => onOpen(post.id)}
    >
      <img
        src={post.imageContentUrls?.[0] || post.userAvatarUrl || DEFAULT_AVATAR_URL}
        alt={post.content || "Post preview"}
        className={style.previewImage}
      />
      <div className={style.resultTextGroup}>
        <strong>{post.username ? `@${post.username}` : "Unknown user"}</strong>
        <span>{getPostPreview(post.content)}</span>
        {Array.isArray(post.topics) && post.topics.length > 0 && (
          <div className={style.resultTopics}>
            {post.topics.map((topic) => (
              <span
                key={topic.slug}
                className={style.resultTopicPill}
                style={topicTagStyle(topic.slug)}
              >
                #{topicDisplayName(topic.slug, topic.name)}
              </span>
            ))}
          </div>
        )}
      </div>
    </button>
  );
}

function SearchSection({ title, count, loading, children, emptyMessage }) {
  const hasContent = Array.isArray(children)
    ? children.length > 0
    : Boolean(children);

  return (
    <section className={style.section}>
      <div className={style.sectionHeader}>
        <h2>{title}</h2>
        <span>{loading ? "–" : count}</span>
      </div>

      {loading ? (
        <Skeleton kind="search" label={`Loading ${title.toLowerCase()}`}>
          <div className={style.resultItem} aria-hidden="true">
            <span className="skeleton-block size-[54px] shrink-0 rounded-lg" />
            <div className="grow">
              <span className="skeleton-block h-3 w-24" />
              <span className="skeleton-block mt-2 h-3 w-3/4" />
            </div>
          </div>
        </Skeleton>
      ) : hasContent ? children : <div className={style.emptySection}>{emptyMessage}</div>}
    </section>
  );
}
