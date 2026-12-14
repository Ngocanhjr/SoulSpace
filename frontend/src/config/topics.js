export const TOPICS = [
  { slug: "hoc-tap", label: "hoc_tap", name: "Study", viName: "Học tập", aliases: ["education", "learning", "school"], bg: "#e8f1ff", text: "#1d4ed8", border: "#bfdbfe" },
  { slug: "cong-viec", label: "cong_viec", name: "Work", viName: "Công việc", aliases: ["career", "job", "office"], bg: "#eef2ff", text: "#4338ca", border: "#c7d2fe" },
  { slug: "tinh-cam", label: "tinh_cam", name: "Relationships", viName: "Tình cảm", aliases: ["love", "dating", "romance"], bg: "#fdf2f8", text: "#be185d", border: "#fbcfe8" },
  { slug: "gia-dinh", label: "gia_dinh", name: "Family", viName: "Gia đình", aliases: ["home", "parents"], bg: "#fff7ed", text: "#c2410c", border: "#fed7aa" },
  { slug: "suc-khoe", label: "suc_khoe", name: "Health", viName: "Sức khỏe", aliases: ["wellness", "fitness", "medical"], bg: "#ecfdf5", text: "#047857", border: "#a7f3d0" },
  { slug: "cuoc-song", label: "cuoc_song", name: "Lifestyle", viName: "Cuộc sống", aliases: ["life", "daily", "living"], bg: "#f0fdfa", text: "#0f766e", border: "#99f6e4" },
  { slug: "tai-chinh", label: "tai_chinh", name: "Finance", viName: "Tài chính", aliases: ["money", "investing", "business"], bg: "#fefce8", text: "#a16207", border: "#fde68a" },
  { slug: "cong-nghe", label: "cong_nghe", name: "Technology", viName: "Công nghệ", aliases: ["tech", "software", "ai", "coding"], bg: "#ecfeff", text: "#0e7490", border: "#a5f3fc" },
  { slug: "giai-tri", label: "giai_tri", name: "Entertainment", viName: "Giải trí", aliases: ["music", "movies", "games", "fun"], bg: "#f5f3ff", text: "#6d28d9", border: "#ddd6fe" },
  { slug: "the-thao", label: "the_thao", name: "Sports", viName: "Thể thao", aliases: ["sport", "running", "football", "gym"], bg: "#f0fdf4", text: "#15803d", border: "#bbf7d0" },
  { slug: "du-lich", label: "du_lich", name: "Travel", viName: "Du lịch", aliases: ["trip", "vacation", "tourism"], bg: "#eff6ff", text: "#0369a1", border: "#bae6fd" },
  { slug: "am-thuc", label: "am_thuc", name: "Food", viName: "Ẩm thực", aliases: ["cuisine", "cooking", "dining", "drink"], bg: "#fef2f2", text: "#b91c1c", border: "#fecaca" },
  { slug: "lam-dep", label: "lam_dep", name: "Beauty", viName: "Làm đẹp", aliases: ["skincare", "makeup", "cosmetics"], bg: "#faf5ff", text: "#9333ea", border: "#e9d5ff" },
  { slug: "mua-sam", label: "mua_sam", name: "Shopping", viName: "Mua sắm", aliases: ["fashion", "store", "deals"], bg: "#fff1f2", text: "#be123c", border: "#fecdd3" },
  { slug: "xa-hoi", label: "xa_hoi", name: "Society", viName: "Xã hội", aliases: ["community", "news", "culture"], bg: "#f1f5f9", text: "#334155", border: "#cbd5e1" },
];

const BY_SLUG = new Map(TOPICS.map((t) => [t.slug, t]));

export function normalizeSlug(value) {
  return String(value || "").trim().toLowerCase().replace(/_/g, "-");
}

export function topicBySlug(slug) {
  return BY_SLUG.get(normalizeSlug(slug)) || null;
}

export function topicDisplayName(slug, fallback) {
  return topicBySlug(slug)?.name || fallback || slug;
}

export function topicTagStyle(slug) {
  const info = topicBySlug(slug);
  if (!info) {
    return { backgroundColor: "#f3f4f6", color: "#374151", borderColor: "#e5e7eb" };
  }
  return { backgroundColor: info.bg, color: info.text, borderColor: info.border };
}

export function normalizeVi(value) {
  return String(value || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d")
    .replace(/Đ/g, "d")
    .toLowerCase()
    .replace(/[^a-z0-9\s-]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function matchTopicsByQuery(rawQuery, catalog = TOPICS) {
  const q = normalizeVi(rawQuery);
  if (!q) return [];
  const source = catalog.length ? catalog : TOPICS;
  const matched = [];
  for (const item of source) {
    const base = topicBySlug(item.slug) || item;
    const candidates = [
      base.name,
      base.viName,
      item.name,
      item.slug.replace(/-/g, " "),
      ...(base.aliases || []),
    ]
      .filter(Boolean)
      .map(normalizeVi);

    let bestScore = 0;
    for (const term of candidates) {
      if (term === q) bestScore = Math.max(bestScore, 3);
      else if (term.startsWith(q)) bestScore = Math.max(bestScore, 2);
      else if (term.includes(q) || (q.length >= 3 && q.includes(term))) {
        bestScore = Math.max(bestScore, 1);
      }
    }
    if (bestScore > 0) {
      matched.push({ item, score: bestScore });
    }
  }
  matched.sort((a, b) => b.score - a.score || (b.item.posts || 0) - (a.item.posts || 0));
  return matched.map((m) => m.item);
}
