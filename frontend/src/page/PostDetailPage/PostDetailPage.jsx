import { useEffect, useMemo, useState, useRef } from "react";
import {useLocation, useNavigate, useParams, useSearchParams} from "react-router-dom";
import { api, apiErrorMessage } from "../../config/api";
import { useAuth } from "../../config/auth";
import { useLikes } from "../../config/useLikes";
import { toggleShare } from "../../config/shares";
import { toast } from "sonner";
import { ArrowLeft } from "lucide-react";
import { Button } from "@/Components/ui/button";
import RepostIcon from "../../Components/RepostIcon";
import CommentPopup from "../../Components/Comment/CommentPopup.jsx";
import ModerationNotice from "../../Components/ModerationNotice.jsx";
import style from "./PostDetailPage.module.css";
import { DEFAULT_AVATAR_URL } from "../../config/assets";
import Timestamp from "../../Components/Timestamp";
import { PostSkeleton } from "../../Components/Skeleton";
import { TopicTags, TopicFeedbackBar } from "../../Components/TopicTags";

export default function PostDetailPage() {
  const { postId } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
    const [searchParams, setSearchParams] = useSearchParams();
    const targetCommentId = searchParams.get("comment");
  const [post, setPost] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [isCommentPopupOpen, setIsCommentPopupOpen] = useState(false);

  const { user } = useAuth();
  const currentUserId = user?.id || "";
  const [sharing, setSharing] = useState(false);
  const shareRequest = useRef(false);
  const shareActor = useRef(currentUserId);
  useEffect(() => { shareActor.current = currentUserId; }, [currentUserId]);
  const likes = useLikes(currentUserId, (path, next) => {
    setPost((current) => current && path === "/api/v1/blogs/" + current.id + "/like" ? { ...current, ...next } : current);
  });

  const isSearchMode = useMemo(
    () => location.pathname.startsWith("/search/"),
    [location.pathname]
  );

  useEffect(() => {
    const controller = new AbortController();
    const fetchPost = async () => {
      const read = likes.startRead();
      try {
        setLoading(true);
        setLoadFailed(false);
        const response = await api.get(`/api/v1/blogs/${postId}`, { signal: controller.signal });
        if (controller.signal.aborted) return;

        let nextPost = response.data || null;

        if (nextPost) {
          nextPost.liked =
            Array.isArray(nextPost.likedUserIds) && currentUserId
              ? nextPost.likedUserIds.includes(currentUserId)
              : false;
          nextPost.likesCount = nextPost.likesCount || 0;
          nextPost.commentsCount = nextPost.commentsCount || 0;
          nextPost.sharesCount = nextPost.sharesCount || 0;
          nextPost = likes.merge("/api/v1/blogs/" + postId + "/like", nextPost, read);
        }

        setPost(nextPost);
      } catch (error) {
        if (controller.signal.aborted) return;
        setPost(null);
        setLoadFailed(error.response?.status !== 404);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    };

    if (postId) {
      fetchPost();
    }
    return () => controller.abort();
  }, [postId, currentUserId, likes, loadAttempt]);

  const handleBack = () => {
    if (isSearchMode) {
      navigate("/search");
      return;
    }

    navigate(-1);
  };

  const handleCommentAdded = (nextCommentsCount) => {
    setPost((prev) =>
      prev
        ? {
            ...prev,
            commentsCount:
              typeof nextCommentsCount === "number"
                ? nextCommentsCount
                : (prev.commentsCount || 0) + 1,
          }
        : prev
    );
  };

  const handleAction = async (type) => {
    if (!post) return;
    if (type === "COMMENT") {
      setIsCommentPopupOpen(true);
      return;
    }
    if (!currentUserId) {
      toast.error("Please sign in to interact.");
      return;
    }
    if (type === "LIKE") {
      likes.toggle("/api/v1/blogs/" + post.id + "/like", post.liked, post.likesCount);
      return;
    }
    if (shareRequest.current || (!post.published && !post.sharedByMe)) return;
    shareRequest.current = true;
    setSharing(true);
    try {
      const result = await toggleShare(post, currentUserId, (next) => {
        if (shareActor.current === currentUserId) {
          setPost((current) => current?.id === post.id ? { ...current, ...next } : current);
        }
      });
      if (shareActor.current !== currentUserId) return;
      if (result.unavailable) setPost(null);
      if (result.warning) toast.warning(result.message);
      else toast.success(result.message);
    } catch (error) {
      if (shareActor.current !== currentUserId) return;
      if (error.response?.status === 404) setPost(null);
      toast.error(apiErrorMessage(error, "Unable to repost this post."));
    } finally {
      shareRequest.current = false;
      setSharing(false);
    }
  };

  const heading = (
    <div className={style.topBar}>
      <button type="button" className={style.backButton} aria-label="Back" onClick={handleBack}>
        <ArrowLeft size={18} />
      </button>
      <h1 className={style.title}>Posts</h1>
    </div>
  );

  if (loading) return (
    <div className={style.wrapper}>
      {heading}
      <div className={style.card}><PostSkeleton count={1} label="Loading post" /></div>
    </div>
  );

  if (loadFailed) {
    return (
      <div className={style.state} role="alert">
        <p>Unable to load post details.</p>
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="mt-2"
          onClick={() => setLoadAttempt((attempt) => attempt + 1)}
        >
          Try again
        </Button>
      </div>
    );
  }

  if (!post) {
    return <div className={style.state}>Post not found.</div>;
  }

  return (
    <>
      <div className={style.wrapper}>
        {heading}

        <div className={style.card}>
          <div className={style.header}>
            <img
              src={post.userAvatarUrl || DEFAULT_AVATAR_URL}
              alt="User Avatar"
              className={style.avatar}
            />
            <div className={style.userInfo}>
              <strong>{post.username ? `@${post.username}` : "Unknown user"}</strong>
                <Timestamp value={post.createdAt} relative={false} />
            </div>
          </div>

          <ModerationNotice
            targetLabel="Bài viết"
            moderationStatus={post.moderationStatus}
            moderationReason={post.moderationReason}
            moderationCaseId={post.moderationCaseId}
            appealStatus={post.appealStatus}
            reviewNote={post.reviewNote}
            onAppealed={() => setLoadAttempt((a) => a + 1)}
          />

          <div className={style.content}>{post.content}</div>

          <TopicTags topics={post.topics} />
          <TopicFeedbackBar
            post={post}
            currentUserId={currentUserId}
            onUpdated={() => setLoadAttempt((attempt) => attempt + 1)}
          />

          {Array.isArray(post.imageContentUrls) &&
            post.imageContentUrls.map((url, index) => (
              <img
                key={index}
                src={url}
                className={style.image}
                alt={`Post image ${index}`}
              />
            ))}

          <div className={style.statusBar}>
            <button
              type="button"
              className={`${style.btn} ${style.btnLike} ${
                post.liked ? style.btnLikeActive : ""
              }`}
              aria-label={post.liked ? "Unlike" : "Like"}
              title={post.liked ? "Unlike" : "Like"}
              aria-pressed={post.liked}
              onClick={() => handleAction("LIKE")}
            >
              <span className={style.icon} />
            </button>
            <span>{post.likesCount}</span>

            <button
              type="button"
              className={`${style.btn} ${style.btnComment}`}
              aria-label="Comments"
              title="Comments"
              onClick={() => handleAction("COMMENT")}
            >
              <span className={style.icon} />
            </button>
            <span>{post.commentsCount}</span>

            <button
              type="button"
              className={`${style.btn} ${style.btnShare}`}
              aria-label={post.sharedByMe ? "Remove repost" : "Repost"}
              aria-pressed={Boolean(post.sharedByMe)}
              aria-busy={sharing}
              disabled={sharing || (!post.published && !post.sharedByMe)}
              title={post.sharedByMe ? "Reposted · Click to remove" : post.published ? "Repost" : "Only public posts can be reposted"}
              onClick={() => handleAction("SHARE")}
            >
              <RepostIcon checked={post.sharedByMe} className={style.icon} aria-hidden="true" />
            </button>
            <span>{post.sharesCount}</span>
          </div>
        </div>
      </div>

        {(isCommentPopupOpen || targetCommentId) && (
        <CommentPopup
          postId={post.id}
          targetCommentId={targetCommentId}
          onClose={() => {
              setIsCommentPopupOpen(false);
              if (targetCommentId) {
                  const next = new URLSearchParams(searchParams);
                  next.delete("comment");
                  setSearchParams(next, {replace: true});
              }
          }}
          onCommentAdded={handleCommentAdded}
        />
      )}
    </>
  );
}
