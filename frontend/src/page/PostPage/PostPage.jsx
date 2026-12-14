import { useState, useRef, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { api, apiErrorMessage } from "../../config/api";
import { refreshSession, useAuth } from "../../config/auth";
import { DEFAULT_AVATAR_URL } from "../../config/assets";
import style from "./PostPage.module.css";
import { toast } from "sonner";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/Components/ui/select";
import { Button } from "@/Components/ui/button";
import { Plus, Sparkles, ThumbsDown, ThumbsUp, X } from "lucide-react";
import { validPostContent, validPostImages } from "../../config/postValidation";
import { TOPICS, topicBySlug, topicTagStyle } from "../../config/topics";
const UploadIcon = () => (
  <svg
    xmlns="http://www.w3.org/2000/svg"
    width="24"
    height="24"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
    className="w-6 h-6 block text-gray-700 group-hover:text-blue-600 transition-colors"
  >
    <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
    <polyline points="17 8 12 3 7 8" />
    <line x1="12" x2="12" y1="3" y2="15" />
  </svg>
);
export default function PostPage() {
  const [body, setBody] = useState("");
  const [publish, setPublish] = useState(true);
  const [files, setFiles] = useState([]);
  const [previewUrls, setPreviewUrls] = useState([]);
  const [progress, setProgress] = useState(0);
  const { user, ready, error: authError } = useAuth();
  const navigate = useNavigate();
  const fileInputRef = useRef(null);
  const [isSubmit, setIsSubmit] = useState(false);

  // Real-time AI topic suggestions & author feedback state
  const [selectedSlugs, setSelectedSlugs] = useState([]);
  const [suggestedSlugs, setSuggestedSlugs] = useState([]);
  const [suggestedScores, setSuggestedScores] = useState({});
  const [suggestedMeta, setSuggestedMeta] = useState(null); // { modelId, modelVersion }
  const [suggestLoading, setSuggestLoading] = useState(false);
  const [userEditedTopics, setUserEditedTopics] = useState(false);
  const [suggestionRating, setSuggestionRating] = useState(""); // "" | "UP" | "DOWN"
  const [pickerOpen, setPickerOpen] = useState(false);
  const userEditedRef = useRef(false);
  useEffect(() => {
    userEditedRef.current = userEditedTopics;
  }, [userEditedTopics]);

  useEffect(() => {
    const trimmed = body.trim();
    if (trimmed.length < 8) {
      setSuggestLoading(false);
      if (!userEditedRef.current) {
        setSelectedSlugs([]);
      }
      setSuggestedSlugs([]);
      setSuggestedScores({});
      setSuggestedMeta(null);
      setSuggestionRating("");
      return;
    }
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setSuggestLoading(true);
      try {
        const { data } = await api.post(
          "/api/v1/topics/suggest",
          { text: trimmed },
          { signal: controller.signal },
        );
        if (controller.signal.aborted) return;
        const slugs = Array.isArray(data?.selected)
          ? data.selected.map((item) => item.slug).filter(Boolean)
          : [];
        const scores = {};
        if (Array.isArray(data?.selected)) {
          for (const item of data.selected) {
            if (item?.slug && typeof item.confidence === "number" && Number.isFinite(item.confidence)) {
              scores[item.slug] = item.confidence;
            }
          }
        }
        setSuggestedSlugs(slugs);
        setSuggestedScores(scores);
        setSuggestedMeta(
          data?.modelId && data?.modelVersion
            ? { modelId: data.modelId, modelVersion: data.modelVersion }
            : null,
        );
        if (!userEditedRef.current) {
          setSelectedSlugs(slugs);
          setSuggestionRating("");
        }
      } catch {
        // Graceful fallback: never interrupt composing when ML service is offline.
      } finally {
        if (!controller.signal.aborted) setSuggestLoading(false);
      }
    }, 650);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [body]);

  const removeTopic = (slug) => {
    setUserEditedTopics(true);
    setSelectedSlugs((prev) => prev.filter((item) => item !== slug));
    if (suggestionRating === "UP") setSuggestionRating("");
  };

  const toggleTopic = (slug) => {
    setUserEditedTopics(true);
    setSelectedSlugs((prev) => {
      if (prev.includes(slug)) return prev.filter((item) => item !== slug);
      if (prev.length >= 5) {
        toast.warning("You can select up to 5 topics per post.");
        return prev;
      }
      return [...prev, slug];
    });
    if (suggestionRating === "UP") setSuggestionRating("");
  };
  useEffect(() => {
    const urls = files.map((file) => URL.createObjectURL(file));
    setPreviewUrls(urls);
    return () => urls.forEach((url) => URL.revokeObjectURL(url));
  }, [files]);

  const handleFileChange = (e) => {
    const selectedFiles = Array.from(e.target.files);
    e.target.value = "";
    if (selectedFiles.length === 0) return;
    if (!validPostImages(selectedFiles, files.length)) {
      toast.error(
        "Choose up to 10 JPEG/PNG images, each no larger than 10 MiB.",
      );
      return;
    }
    setFiles([...files, ...selectedFiles]);
  };

  // ✅ Xóa một hình
  const handleRemoveImage = (index) => {
    const newFiles = [...files];
    newFiles.splice(index, 1);
    setFiles(newFiles);

    if (newFiles.length === 0 && fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const postNews = async () => {
    if (isSubmit) return;
    if (!user) {
      toast.error("Please sign in to create a post.");
      return;
    }
    if (!validPostContent(body, files.length)) {
      toast.error(
        "Add text or images. Text must be no longer than 5,000 characters.",
      );
      return;
    }
    setIsSubmit(true);
    const loadingToast = toast.loading("Uploading...");

    try {
      const formData = new FormData();
      formData.append("content", body);
      formData.append("published", publish ? "true" : "false");
      if (selectedSlugs.length > 0 || userEditedTopics || suggestedMeta) {
        formData.append("topics", selectedSlugs.join(","));
        formData.append("topicMode", userEditedTopics ? "MANUAL" : "AUTO");
      }
      if (suggestedMeta) {
        formData.append("suggestedTopics", suggestedSlugs.join(","));
        const scorePairs = Object.entries(suggestedScores)
          .map(([slug, score]) => `${slug}:${Number(score).toFixed(4)}`)
          .join(",");
        if (scorePairs) {
          formData.append("suggestedConfidences", scorePairs);
        }
        formData.append("suggestedModelId", suggestedMeta.modelId);
        formData.append("suggestedModelVersion", suggestedMeta.modelVersion);
      }
      if (suggestionRating) {
        formData.append("suggestionRating", suggestionRating);
      }
      files.forEach((file) => formData.append("files", file));

      const response = await api.post("/api/v1/blogs", formData, {
        onUploadProgress: (e) => {
          const percent = e.total ? Math.round((e.loaded * 100) / e.total) : 0;
          setProgress(percent);
        },
      });

      if (response.data.moderationStatus === "HIDDEN") {
        toast.warning(
          "Bài viết đã bị tạm ẩn do phát hiện ngôn từ không chuẩn mực. Bạn có thể gửi khiếu nại nếu đây là nhầm lẫn.",
          { id: loadingToast, duration: 6000 },
        );
        navigate(`/post/${response.data.blogId}`);
      } else {
        toast.success("Post successful!", { id: loadingToast });
        if (response.data.failedFiles?.length) {
          toast.warning(
            `Post saved; ${response.data.failedFiles.length} images failed to upload.`,
          );
        }
        navigate(publish ? "/" : "/user");
      }
    } catch (error) {
      toast.error(
        apiErrorMessage(
          error,
          "Unable to publish your post. Please try again.",
        ),
        { id: loadingToast },
      );
    } finally {
      setProgress(0);
      setIsSubmit(false);
    }
  };

  // Khi nhấn "Post"
  const handleSubmit = (e) => {
    e.preventDefault();

    postNews();
  };

  if (!ready) {
    return (
      <section className={style.state}>
        <p role="status">Checking your session...</p>
      </section>
    );
  }
  if (!user) {
    if (!authError) return null;
    return (
      <section className={style.state}>
        <h1 className={style.stateTitle}>Unable to verify your session</h1>
        <p className={style.stateDescription} role="alert">
          Please check your connection and try again.
        </p>
        <Button onClick={() => refreshSession().catch(() => {})}>
          Try again
        </Button>
      </section>
    );
  }

  return (
    <div className={style.boxlayout}>
      {/* --- Tiêu đề --- */}
      <div className={style.infor}>
        <span style={{ fontSize: 17, fontWeight: 560, marginBottom: 15 }}>
          Make your new post
        </span>
      </div>

      {/* --- Nội dung post --- */}
      <div className={style["post-content"]}>
        <div className={style.header_post}>
          <div className={style.avatar_mini_wrapper}>
            <img
              src={user.avatarUrl || DEFAULT_AVATAR_URL}
              alt="AvatarUser"
              className={style.avatar}
            />
          </div>
          <strong>
            <span>@{user.username}</span>
          </strong>
        </div>

        <textarea
          placeholder="Start a new post..."
          className={style.input}
          value={body}
          disabled={isSubmit}
          onChange={(e) => setBody(e.target.value)}
        />
      </div>

      <div className={style.previewContainer}>
        {previewUrls.map((url, index) => (
          <div key={index} className={style.previewWrapper}>
            <img
              src={url}
              alt={`preview-${index}`}
              className={style.previewImage}
            />
            <button
              type="button"
              className={style.removeButton}
              onClick={() => handleRemoveImage(index)}
            >
              ✕
            </button>
          </div>
        ))}
      </div>

      {/* --- AI-suggested & editable topic tags above Publish/Post --- */}
      <div className={style.topicTray}>
        <div className={style.topicTrayRow}>
          <div className={style.topicChips}>
            {selectedSlugs.map((slug) => {
              const info = topicBySlug(slug);
              return (
                <span
                  key={slug}
                  className={style.topicTag}
                  style={topicTagStyle(slug)}
                >
                  #{info?.name ?? slug}
                  <button
                    type="button"
                    className={style.topicRemove}
                    aria-label={`Remove topic ${info?.name ?? slug}`}
                    disabled={isSubmit}
                    onClick={() => removeTopic(slug)}
                  >
                    <X size={12} />
                  </button>
                </span>
              );
            })}

            <button
              type="button"
              className={style.addTopicBtn}
              disabled={isSubmit}
              onClick={() => setPickerOpen((open) => !open)}
            >
              <Plus size={13} />
              {selectedSlugs.length > 0 ? "Add topic" : "Choose topics"}
            </button>

            {suggestLoading && (
              <span className={style.suggestStatus}>
                <Sparkles size={13} /> Suggesting topics…
              </span>
            )}
          </div>

          {!suggestLoading && suggestedMeta && (
            <div className={style.suggestFeedback}>
              <span className={style.suggestHint}>
                <Sparkles size={12} /> AI suggestion:
              </span>
              <button
                type="button"
                className={`${style.rateBtn} ${suggestionRating === "UP" ? style.rateBtnGood : ""}`}
                disabled={isSubmit}
                title="AI topic suggestion is accurate"
                onClick={() => {
                  setSuggestionRating("UP");
                  setPickerOpen(false);
                }}
              >
                <ThumbsUp size={12} /> Accurate
              </button>
              <button
                type="button"
                className={`${style.rateBtn} ${suggestionRating === "DOWN" ? style.rateBtnBad : ""}`}
                disabled={isSubmit}
                title="Adjust suggested topics"
                onClick={() => {
                  setSuggestionRating("DOWN");
                  setPickerOpen(true);
                }}
              >
                <ThumbsDown size={12} /> Edit
              </button>
            </div>
          )}
        </div>

        {pickerOpen && (
          <div className={style.topicPicker} role="group" aria-label="All 15 topics">
            {TOPICS.map((topic) => {
              const active = selectedSlugs.includes(topic.slug);
              return (
                <button
                  key={topic.slug}
                  type="button"
                  className={style.pickerOption}
                  style={active ? topicTagStyle(topic.slug) : undefined}
                  aria-pressed={active}
                  disabled={isSubmit}
                  onClick={() => toggleTopic(topic.slug)}
                >
                  {active ? "✓ " : "+ "}
                  {topic.name}
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* --- Tuỳ chọn & nút Post --- */}
      <div className={style.option}>
        <div className={style.leftbuttons}>
          <Select
            onValueChange={(value) => {
              setPublish(value === "true");
            }}
            defaultValue={String(publish)}
          >
            <SelectTrigger className="w-[180px] border-accent-foreground cursor-pointer">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="true">
                <span style={{ fontWeight: "bold" }}>Publish</span>
              </SelectItem>
              <SelectItem value="false">
                <span style={{ fontWeight: "bold" }}>Private</span>
              </SelectItem>
            </SelectContent>
          </Select>
          <label
            htmlFor="fileInput"
            className="group cursor-pointer  rounded-lg border flex items-center justify-center bg-white shadow-sm transition-all h-10 w-10"
          >
            <UploadIcon />
          </label>

          <input
            id="fileInput"
            type="file"
            accept="image/jpeg,image/png"
            disabled={isSubmit}
            multiple
            ref={fileInputRef}
            onChange={handleFileChange}
            className={style.fileInput}
          />
        </div>
        <Button
          onClick={handleSubmit}
          disabled={isSubmit}
          className="w-30 h-10 cursor-pointer"
        >
          Post
        </Button>
      </div>

      {progress > 0 && progress < 100 && (
        <div
          className={style.progressBar}
          role="progressbar"
          aria-label="Upload progress"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={progress}
        >
          <div
            className={style.progressFill}
            style={{ width: `${progress}%` }}
          />
        </div>
      )}
    </div>
  );
}
