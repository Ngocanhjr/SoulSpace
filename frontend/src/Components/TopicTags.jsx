import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Sparkles, ThumbsDown, ThumbsUp } from "lucide-react";
import { toast } from "sonner";
import { api, apiErrorMessage } from "../config/api";
import { TOPICS, topicDisplayName, topicTagStyle } from "../config/topics";
import style from "./TopicTags.module.css";

export function TopicTags({ topics, className = "" }) {
  const navigate = useNavigate();
  if (!Array.isArray(topics) || topics.length === 0) return null;

  return (
    <div className={`${style.tagList} ${className}`.trim()} aria-label="Post topics">
      {topics.map((topic) => (
        <button
          key={topic.slug}
          type="button"
          className={style.tagChip}
          style={topicTagStyle(topic.slug)}
          onClick={(event) => {
            event.stopPropagation();
            navigate(`/search?topic=${encodeURIComponent(topic.slug)}`);
          }}
        >
          #{topicDisplayName(topic.slug, topic.name)}
        </button>
      ))}
    </div>
  );
}

export function TopicFeedbackBar({ post, currentUserId, onUpdated }) {
  const [status, setStatus] = useState("idle"); // idle | editing | done
  const [selectedSlugs, setSelectedSlugs] = useState(() =>
    Array.isArray(post?.topics) ? post.topics.map((t) => t.slug) : []
  );
  const [applyToPost, setApplyToPost] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  if (!post || !currentUserId) return null;
  const hasTopics = Array.isArray(post.topics) && post.topics.length > 0;
  const isOwner = currentUserId === post.userId;
  if (!hasTopics && !isOwner) return null;

  const submit = async (accurate, slugs = []) => {
    if (submitting) return;
    setSubmitting(true);
    try {
      const { data } = await api.post(`/api/v1/blogs/${post.id}/topic-feedback`, {
        accurate,
        suggestedSlugs: accurate ? [] : slugs,
        applyToPost: !accurate && isOwner && applyToPost,
      });
      setStatus("done");
      if (data?.appliedToPost) {
        toast.success("Post topics updated and feedback recorded.");
        onUpdated?.();
      } else {
        toast.success(accurate ? "Thanks for confirming the topic!" : "Thanks! Your topic suggestion has been recorded.");
      }
    } catch (error) {
      toast.error(apiErrorMessage(error, "Unable to submit feedback right now."));
    } finally {
      setSubmitting(false);
    }
  };

  const toggleSlug = (slug) => {
    setSelectedSlugs((prev) => {
      if (prev.includes(slug)) return prev.filter((item) => item !== slug);
      if (prev.length >= 5) {
        toast.warning("You can select up to 5 topics.");
        return prev;
      }
      return [...prev, slug];
    });
  };

  if (status === "done") {
    return (
      <div className={style.feedbackBox}>
        <span className={style.doneText}>Thanks for rating the topic classification on this post.</span>
      </div>
    );
  }

  return (
    <div className={style.feedbackBox}>
      <div className={style.feedbackRow}>
        <span className={style.feedbackLabel}>
          <Sparkles size={14} />
          {post.categoryMode === "MANUAL"
            ? "Topics selected by the author"
            : "AI-classified topics · Are they accurate?"}
        </span>
        <div className={style.feedbackActions}>
          <button
            type="button"
            className={`${style.feedbackBtn} ${style.feedbackBtnGood}`}
            disabled={submitting || !hasTopics}
            onClick={() => void submit(true)}
          >
            <ThumbsUp size={13} /> Accurate
          </button>
          <button
            type="button"
            className={`${style.feedbackBtn} ${status === "editing" ? style.feedbackBtnEdit : ""}`}
            disabled={submitting}
            onClick={() => {
              setSelectedSlugs(Array.isArray(post.topics) ? post.topics.map((t) => t.slug) : []);
              setStatus((prev) => (prev === "editing" ? "idle" : "editing"));
            }}
          >
            <ThumbsDown size={13} /> Suggest edit
          </button>
        </div>
      </div>

      {status === "editing" && (
        <>
          <div className={style.pickerGrid}>
            {TOPICS.map((topic) => {
              const active = selectedSlugs.includes(topic.slug);
              return (
                <button
                  key={topic.slug}
                  type="button"
                  className={style.pickerChip}
                  style={active ? topicTagStyle(topic.slug) : undefined}
                  aria-pressed={active}
                  onClick={() => toggleSlug(topic.slug)}
                >
                  {active ? "✓ " : "+ "}
                  {topic.name}
                </button>
              );
            })}
          </div>
          <div className={style.pickerFooter}>
            {isOwner ? (
              <label className={style.applyCheck}>
                <input
                  type="checkbox"
                  checked={applyToPost}
                  onChange={(e) => setApplyToPost(e.target.checked)}
                />
                Update topics on my post
              </label>
            ) : (
              <span className={style.feedbackLabel}>Select 1–5 best-matching topics</span>
            )}
            <button
              type="button"
              className={style.submitBtn}
              disabled={submitting || selectedSlugs.length === 0}
              onClick={() => void submit(false, selectedSlugs)}
            >
              {submitting ? "Submitting..." : "Submit feedback"}
            </button>
          </div>
        </>
      )}
    </div>
  );
}
